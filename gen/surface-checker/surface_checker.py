"""Surface checker: cheap pre-verification rejection of a generated candidate."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

GATE_VERSION = "surface-checker@1.2.0"

_TIMEOUT = 60
_PROVISION_TIMEOUT = 600

_ADAPTER_SCRIPT = r"""
import sys, json, importlib.util
from pathlib import Path
path, mode, arg = sys.argv[1], sys.argv[2], sys.argv[3]
spec = importlib.util.spec_from_file_location(Path(path).stem, path)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
def get(o, k):
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)
if mode == "provision":
    r = mod.provision(Path(arg))
    print(json.dumps({k: get(r, k) for k in ("ok", "reason", "interpreter")}))
else:
    r = mod.surface(Path(arg))
    print(json.dumps(list(get(r, "names"))))
"""

_DEP_SCRIPT = r"""
import sys, json, importlib
m = importlib.import_module(sys.argv[1])
names = json.loads(sys.argv[2])
has = []
for n in names:
    ok = hasattr(m, n)
    if not ok:
        try:
            importlib.import_module(sys.argv[1] + "." + n)
            ok = True
        except Exception:
            ok = False
    has.append(ok)
print(json.dumps(has))
"""


@dataclass
class SurfaceReport:
    ok: bool
    findings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "findings": [dict(f) for f in self.findings]}


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _last_line(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def _env(pythonpath: Path) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(pythonpath)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _frontmatter(path: Path) -> list:
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out = []
    for ln in lines[1:]:
        if ln.strip() == "---":
            break
        out.append(ln)
    return out


def _inline_list(lines: list, key: str) -> list:
    for ln in lines:
        if ln.startswith(key + ":"):
            text = ln[ln.find("[") + 1:ln.rfind("]")] if "[" in ln else ""
            return [i.strip().strip("'\"") for i in text.split(",") if i.strip()]
    return []


def _scalar(lines: list, key: str) -> str:
    for ln in lines:
        if ln.startswith(key + ":"):
            return ln.split(":", 1)[1].strip().strip("'\"")
    return ""


def _adapter_path(repo_root: Path, kind: str) -> Path | None:
    rel = Path("gen") / f"kind-{kind}" / f"kind_{kind.replace('-', '_')}.py"
    for base in (repo_root, _tool_root()):
        candidate = base / rel
        if candidate.is_file():
            return candidate
    return None


def _run_adapter(adapter: Path, mode: str, arg: Path, timeout: int):
    """Returns (parsed_stdout, error) where error is None, 'timeout' or a stderr line."""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", _ADAPTER_SCRIPT, str(adapter), mode, str(arg)],
            capture_output=True, text=True, timeout=timeout,
            env=_env(adapter.parent),
        )
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if proc.returncode != 0:
        return None, _last_line(proc.stderr)
    return json.loads(_last_line(proc.stdout)), None


def _provision(repo_root: Path, kind: str, adapter: Path):
    """Returns (ok, reason, interpreter)."""
    result, err = _run_adapter(adapter, "provision", repo_root, _PROVISION_TIMEOUT)
    if err == "timeout":
        return False, f"{kind} environment: timed out", None
    if err is not None:
        return False, f"{kind} environment: {err}", None
    if not result.get("ok"):
        return False, result.get("reason"), None
    return True, None, result.get("interpreter")


def _innermost_scopes(tree: ast.AST):
    """Yield (node, scope) for every node; scope is innermost def or None."""
    stack = [(tree, None)]
    while stack:
        node, scope = stack.pop()
        for child in ast.iter_child_nodes(node):
            child_scope = child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else scope
            yield child, scope
            stack.append((child, child_scope))


_CALL_RE = re.compile(r"importlib\.import_module\(|module_from_spec\(|exec_module\(|\b_load\w*\(")


def _uses(code_dir: Path, dep_slug: str, dep_mod: str) -> set:
    quoted = re.compile(r"""(['"])(?:%s|%s)\1""" % (re.escape(dep_slug), re.escape(dep_mod)))
    names = set()
    for path in sorted(code_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        src = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        aliases = set()
        uses = []
        for node, scope in _innermost_scopes(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                rhs = ast.get_source_segment(src, node.value) or ""
                if _CALL_RE.search(rhs) and quoted.search(rhs):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    for t in targets:
                        if isinstance(t, ast.Name):
                            aliases.add((t.id, scope))
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                uses.append((node.value.id, node.attr, scope))
        for alias, attr, scope in uses:
            if attr.startswith("__"):
                continue
            if alias == dep_mod or (alias, scope) in aliases or (alias, None) in aliases:
                names.add(attr)
    return names


def _documented_text(repo_root: Path, dep_slug: str) -> str | None:
    for base in (repo_root, _tool_root()):
        files = sorted((base / "specs" / "components" / dep_slug / "interface").rglob("*.md"))
        if files:
            return "\n".join(f.read_text(encoding="utf-8") for f in files)
    return None


def _dependency_findings(repo_root: Path, code_dir: Path, deps: list, interpreter) -> list:
    findings = []
    for dep in deps:
        dep_slug = dep[len("comp-"):] if dep.startswith("comp-") else dep
        dep_mod = dep_slug.replace("-", "_")
        fm = _frontmatter(repo_root / "specs" / "components" / dep_slug / "component.md")
        if _scalar(fm, "sealed") == "true":
            dep_dir = repo_root / _scalar(fm, "source_path")
        else:
            dep_dir = repo_root / "gen" / dep_slug
        if not dep_dir.is_dir():
            continue
        names = sorted(_uses(code_dir, dep_slug, dep_mod))
        if not names:
            continue
        try:
            proc = subprocess.run(
                [interpreter, "-c", _DEP_SCRIPT, dep_mod, json.dumps(names)],
                capture_output=True, text=True, timeout=_TIMEOUT, env=_env(dep_dir),
            )
        except subprocess.TimeoutExpired:
            continue
        if proc.returncode != 0:
            continue
        has = json.loads(_last_line(proc.stdout))
        doc = _documented_text(repo_root, dep_slug)
        for name, present in zip(names, has):
            if not present:
                findings.append({
                    "kind": "dependency_name",
                    "message": f"{dep_slug} has no {name}, which the candidate uses",
                })
            elif doc is not None and not re.search(r"\b" + re.escape(name) + r"\b", doc):
                findings.append({
                    "kind": "dependency_undocumented",
                    "message": f"{dep_slug} does not document {name}, which the candidate uses",
                })
    return findings


def _cli_findings(repo_root: Path, slug: str, module: str, code_dir: Path, interpreter) -> list:
    lib = repo_root / "specs" / "components" / slug / "interface" / "library.md"
    if not lib.is_file():
        return []
    implements = any(
        ln.startswith("Implements:") and "specs/architecture/cli-conventions.md" in ln
        for ln in lib.read_text(encoding="utf-8").splitlines()
    )
    if not implements:
        return []
    code = f'import sys, {module}; sys.exit({module}.main(["--hotdocs-smoke-unknown"]))'
    try:
        proc = subprocess.run(
            [interpreter, "-c", code],
            capture_output=True, text=True, timeout=_TIMEOUT, env=_env(code_dir),
        )
    except subprocess.TimeoutExpired:
        return [{"kind": "cli_usage", "message": "timeout"}]
    parts = []
    if proc.returncode != 2:
        parts.append(f"exit {proc.returncode}")
    lines = proc.stderr.splitlines()
    if not (lines and lines[0].startswith("usage error: ")):
        parts.append("no usage error line")
    if "Traceback" in proc.stderr:
        parts.append("traceback")
    if parts:
        return [{"kind": "cli_usage", "message": ", ".join(parts)}]
    return []


def _stated_names(text: str) -> list:
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("```")), None)
    if start is None:
        return []
    names = []
    for ln in lines[start + 1:]:
        if ln.startswith("```"):
            break
        if not ln.strip():
            continue
        tokens = ln.split("(", 1)[0].split()
        if tokens:
            names.append(tokens[-1])
    return names


def _asset_findings(repo_root: Path, slug: str, code_dir: Path, assets: list) -> list:
    findings = []
    provisioned = {}
    for item in assets:
        kind, _, path = item.partition(":")
        kind, path = kind.strip(), path.strip()

        def err(message):
            findings.append({"kind": "asset_error", "message": message})

        adapter = _adapter_path(repo_root, kind)
        if adapter is None:
            err(f"unknown asset kind: {kind}")
            continue
        if kind not in provisioned:
            provisioned[kind] = _provision(repo_root, kind, adapter)
        ok, reason, _ = provisioned[kind]
        if not ok:
            err(f"{path}: {reason}")
            continue
        asset_file = code_dir / path
        if not asset_file.is_file():
            err(f"{path}: no such asset file")
            continue
        file_name = path.rsplit("/", 1)[-1]
        iface = repo_root / "specs" / "components" / slug / "interface" / "assets" / f"{file_name}.md"
        if not iface.is_file():
            err(f"{path}: no interface file interface/assets/{file_name}.md")
            continue
        provided, failure = _run_adapter(adapter, "surface", asset_file, _TIMEOUT)
        if failure is not None:
            err(f"{path}: surface failed: {failure}")
            continue
        provided = set(provided)
        for name in sorted(set(_stated_names(iface.read_text(encoding="utf-8")))):
            if name not in provided:
                findings.append({
                    "kind": "asset_name_missing",
                    "message": f"{path} has no {name}, which its interface states",
                })
    return findings


def check_surface(component_id: str, repo_root: Path, code_dir: Path | None = None) -> SurfaceReport:
    repo_root = Path(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    module = slug.replace("-", "_")
    code_dir = Path(code_dir) if code_dir is not None else repo_root / "gen" / slug

    # R-SURF-006: environment
    adapter = _adapter_path(repo_root, "python")
    if adapter is None:
        return SurfaceReport(False, [{"kind": "environment", "message": "unknown asset kind: python"}])
    ok, reason, interpreter = _provision(repo_root, "python", adapter)
    if not ok:
        return SurfaceReport(False, [{"kind": "environment", "message": reason}])

    # R-SURF-001: import
    try:
        proc = subprocess.run(
            [interpreter, "-c", f"import {module}"],
            capture_output=True, text=True, timeout=_TIMEOUT, env=_env(code_dir),
        )
        import_error = _last_line(proc.stderr) if proc.returncode != 0 else None
    except subprocess.TimeoutExpired:
        import_error = "timeout"
    if import_error is not None:
        return SurfaceReport(False, [{"kind": "import_error", "message": import_error}])

    fm = _frontmatter(repo_root / "specs" / "components" / slug / "component.md")
    findings = []
    # R-SURF-002 / R-SURF-007
    findings += _dependency_findings(repo_root, code_dir, _inline_list(fm, "depends_on"), interpreter)
    # R-SURF-003
    findings += _cli_findings(repo_root, slug, module, code_dir, interpreter)
    # R-SURF-005
    findings += _asset_findings(repo_root, slug, code_dir, _inline_list(fm, "assets"))

    return SurfaceReport(not findings, findings)
