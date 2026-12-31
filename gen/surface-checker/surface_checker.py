"""Surface checker: rejects a generated candidate cheaply before verification."""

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
_LOADER_CALLS = ("import_module", "module_from_spec", "exec_module")

_ADAPTER_SCRIPT = """
import importlib.util, json, sys
from pathlib import Path
path, op, arg = sys.argv[1], sys.argv[2], sys.argv[3]
name = Path(path).stem
spec = importlib.util.spec_from_file_location(name, path)
mod = importlib.util.module_from_spec(spec)
sys.modules[name] = mod
spec.loader.exec_module(mod)
r = getattr(mod, op)(Path(arg))
def g(k):
    return r.get(k) if isinstance(r, dict) else getattr(r, k, None)
if op == "surface":
    print(json.dumps(list(g("names"))))
else:
    print(json.dumps({"ok": bool(g("ok")), "reason": g("reason"), "interpreter": g("interpreter")}))
"""

_DEP_SCRIPT = """
import importlib, json, sys
modname = sys.argv[1]
names = json.loads(sys.argv[2])
m = importlib.import_module(modname)
def has(n):
    if hasattr(m, n):
        return True
    try:
        importlib.import_module(modname + "." + n)
        return True
    except Exception:
        return False
print(json.dumps([n for n in names if not has(n)]))
"""


@dataclass
class SurfaceReport:
    ok: bool
    findings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "findings": [dict(f) for f in self.findings]}


def _finding(kind: str, message: str) -> dict:
    return {"kind": kind, "message": message}


def _report(findings: list) -> SurfaceReport:
    return SurfaceReport(ok=not findings, findings=findings)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parent)


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return (lines or [""])[-1]


def _run(cmd: list, pythonpath: Path, timeout: int):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(pythonpath)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        return subprocess.run(
            cmd,
            env=env,
            cwd=str(pythonpath),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None


def _frontmatter(path: Path) -> dict:
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    result = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        result.setdefault(key.strip(), value.strip())
    return result


def _inline_list(value: str) -> list:
    inner = value.partition("[")[2].partition("]")[0]
    items = [item.strip().strip("\"'") for item in inner.split(",")]
    return [item for item in items if item]


def _adapter(kind: str, repo_root: Path, tool_root: Path):
    rel = Path("gen") / f"kind-{kind}" / f"kind_{kind.replace('-', '_')}.py"
    for base in (repo_root, tool_root):
        if (base / rel).is_file():
            return base / rel
    return None


def _provision(adapter: Path, repo_root: Path, timeout: int):
    proc = _run(
        [sys.executable, "-c", _ADAPTER_SCRIPT, str(adapter), "provision", str(repo_root)],
        adapter.parent,
        timeout,
    )
    if proc is None:
        return None, "timed out"
    if proc.returncode != 0:
        return None, _last_line(proc.stderr)
    return json.loads(_last_line(proc.stdout)), None


# ---------------------------------------------------------------- scopes


def _target_names(node) -> list:
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [n for elt in node.elts for n in _target_names(elt)]
    if isinstance(node, ast.Starred):
        return _target_names(node.value)
    return []


def _call_name(func) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _is_loading(value) -> bool:
    for node in ast.walk(value):
        if isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in _LOADER_CALLS or name.startswith("_load"):
                return True
    return False


def _strings(value) -> set:
    return {
        n.value
        for n in ast.walk(value)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }


def _walk_scope(nodes):
    stack = list(nodes)
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stack.extend(node.decorator_list)
            stack.extend(node.args.defaults)
            stack.extend(d for d in node.args.kw_defaults if d is not None)
        else:
            stack.extend(ast.iter_child_nodes(node))


class _Scope:
    def __init__(self, body, args):
        self.imports = []
        self.loading = []
        self.binds = set()
        self.uses = []
        if args is not None:
            for a in args.posonlyargs + args.args + args.kwonlyargs:
                self.binds.add(a.arg)
            for a in (args.vararg, args.kwarg):
                if a is not None:
                    self.binds.add(a.arg)
        for node in _walk_scope(body):
            self._visit(node)

    def _visit(self, node):
        if isinstance(node, ast.Import):
            self.imports.extend((a.name, a.asname) for a in node.names)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [n for t in targets for n in _target_names(t)]
            self.binds.update(names)
            if node.value is not None and _is_loading(node.value):
                strings = _strings(node.value)
                self.loading.extend((n, strings) for n in names)
        elif isinstance(node, ast.AugAssign):
            self.binds.update(_target_names(node.target))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            self.binds.update(_target_names(node.target))
        elif isinstance(node, ast.withitem):
            self.binds.update(_target_names(node.optional_vars))
        elif isinstance(node, ast.ExceptHandler):
            self.binds.update([node.name] if node.name else [])
        elif isinstance(node, ast.NamedExpr):
            self.binds.update(_target_names(node.target))
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            self.uses.append((node.value.id, node.attr, node.lineno))

    def loads(self, slug: str, module: str) -> set:
        names = set()
        for name, asname in self.imports:
            if asname and name == module:
                names.add(asname)
            if not asname and (name == module or name.startswith(module + ".")):
                names.add(module)
        for name, strings in self.loading:
            if name == module or slug in strings or module in strings:
                names.add(name)
        return names


def _is_dep(scope, file_scope, name, slug, module) -> bool:
    if name in scope.loads(slug, module):
        return True
    if name in scope.binds:
        return False
    if scope is not file_scope:
        return _is_dep(file_scope, file_scope, name, slug, module)
    return name == module


def _parsed_files(code_dir: Path) -> list:
    files = []
    for path in code_dir.rglob("*.py"):
        rel = path.relative_to(code_dir)
        if "__pycache__" in rel.parts:
            continue
        files.append((rel.as_posix(), path))
    result = []
    for rel, path in sorted(files):
        try:
            tree = ast.parse(path.read_bytes())
        except (SyntaxError, ValueError):
            continue
        file_scope = _Scope(tree.body, None)
        scopes = [file_scope] + [
            _Scope(n.body, n.args)
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        result.append((rel, file_scope, scopes))
    return result


def _uses(parsed: list, slug: str, module: str) -> dict:
    found = {}
    for rel, file_scope, scopes in parsed:
        for scope in scopes:
            for alias, attr, line in scope.uses:
                if attr.startswith("__"):
                    continue
                if _is_dep(scope, file_scope, alias, slug, module):
                    found[attr] = min(found.get(attr, (rel, line)), (rel, line))
    return found


def _interface_docs(dep_slug: str, repo_root: Path, tool_root: Path):
    for base in (repo_root, tool_root):
        d = base / "specs" / "components" / dep_slug / "interface"
        files = sorted(d.rglob("*.md")) if d.is_dir() else []
        if files:
            return "\n".join(f.read_text(encoding="utf-8") for f in files)
    return None


def _stated_names(text: str) -> set:
    names = set()
    inside = False
    for line in text.splitlines():
        if line.startswith("```"):
            if inside:
                break
            inside = True
            continue
        if inside:
            names.update(re.findall(r"\S+", line.partition("(")[0])[-1:])
    return names


# ---------------------------------------------------------------- checks


def _check_dependencies(parsed, repo_root, tool_root, comp_fm, interpreter) -> list:
    findings = []
    for dep in _inline_list(comp_fm.get("depends_on", "")):
        dep_slug = dep[len("comp-"):] if dep.startswith("comp-") else dep
        dep_module = dep_slug.replace("-", "_")
        dep_fm = _frontmatter(repo_root / "specs" / "components" / dep_slug / "component.md")
        if dep_fm.get("sealed", "").lower() == "true":
            dep_dir = repo_root / dep_fm.get("source_path", "").strip("\"'")
        else:
            dep_dir = repo_root / "gen" / dep_slug
        if not dep_dir.is_dir():
            continue
        uses = _uses(parsed, dep_slug, dep_module)
        proc = _run(
            [interpreter, "-c", _DEP_SCRIPT, dep_module, json.dumps(sorted(uses))],
            dep_dir,
            _TIMEOUT,
        )
        if proc is None or proc.returncode != 0:
            continue
        missing = set(json.loads(_last_line(proc.stdout)))
        docs = _interface_docs(dep_slug, repo_root, tool_root)
        for name in sorted(uses):
            rel, line = uses[name]
            where = f"which the candidate uses at {rel}:{line}"
            if name in missing:
                findings.append(
                    _finding("dependency_name", f"{dep_slug} has no {name}, {where}")
                )
            elif docs is not None and not re.search(rf"\b{re.escape(name)}\b", docs):
                findings.append(
                    _finding(
                        "dependency_undocumented",
                        f"{dep_slug} does not document {name}, {where}",
                    )
                )
    return findings


def _implements_cli(library_md: Path) -> bool:
    if not library_md.is_file():
        return False
    return any(
        line.startswith("Implements:") and "specs/architecture/cli-conventions.md" in line
        for line in library_md.read_text(encoding="utf-8").splitlines()
    )


def _check_cli(module: str, code_dir: Path, interpreter: str) -> list:
    code = (
        f"import sys, {module}; "
        f"sys.exit({module}.main(['--hotdocs-smoke-unknown']))"
    )
    proc = _run([interpreter, "-c", code], code_dir, _TIMEOUT)
    if proc is None:
        return [_finding("cli_usage", "timeout")]
    parts = []
    if proc.returncode != 2:
        parts.append(f"exit {proc.returncode}")
    if not (proc.stderr.splitlines() or [""])[0].startswith("usage error: "):
        parts.append("no usage error line")
    if "Traceback" in proc.stderr:
        parts.append("traceback")
    return [_finding("cli_usage", ", ".join(parts))] if parts else []


def _check_assets(slug, repo_root, tool_root, code_dir, comp_fm) -> list:
    findings = []
    provisioned = {}
    for item in _inline_list(comp_fm.get("assets", "")):
        kind, _, path = item.partition(":")
        adapter = _adapter(kind, repo_root, tool_root)
        if adapter is None:
            findings.append(_finding("asset_error", f"unknown asset kind: {kind}"))
            continue
        if kind not in provisioned:
            provisioned[kind] = _provision(adapter, repo_root, _TIMEOUT)
        data, err = provisioned[kind]
        if err is not None or not data["ok"]:
            reason = err if err is not None else data["reason"]
            findings.append(_finding("asset_error", f"{path}: {reason}"))
            continue
        asset_file = code_dir / path
        if not asset_file.is_file():
            findings.append(_finding("asset_error", f"{path}: no such asset file"))
            continue
        file_name = path.rsplit("/", 1)[-1]
        iface = (
            repo_root / "specs" / "components" / slug / "interface" / "assets" / f"{file_name}.md"
        )
        if not iface.is_file():
            findings.append(
                _finding(
                    "asset_error",
                    f"{path}: no interface file interface/assets/{file_name}.md",
                )
            )
            continue
        proc = _run(
            [sys.executable, "-c", _ADAPTER_SCRIPT, str(adapter), "surface", str(asset_file)],
            adapter.parent,
            _TIMEOUT,
        )
        if proc is None:
            findings.append(_finding("asset_error", f"{path}: surface failed: timeout"))
            continue
        if proc.returncode != 0:
            findings.append(
                _finding(
                    "asset_error",
                    f"{path}: surface failed: {_last_line(proc.stderr)}",
                )
            )
            continue
        provided = set(json.loads(_last_line(proc.stdout)))
        stated = _stated_names(iface.read_text(encoding="utf-8"))
        for name in sorted(stated - provided):
            findings.append(
                _finding(
                    "asset_name_missing",
                    f"{path} has no {name}, which its interface states",
                )
            )
    return findings


def check_surface(
    component_id: str, repo_root: Path, code_dir: Path | None = None
) -> SurfaceReport:
    repo_root = Path(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    module = slug.replace("-", "_")
    code_dir = Path(code_dir) if code_dir is not None else repo_root / "gen" / slug
    tool_root = _tool_root()

    adapter = _adapter("python", repo_root, tool_root)
    if adapter is None:
        return _report([_finding("environment", "unknown asset kind: python")])
    data, err = _provision(adapter, repo_root, _PROVISION_TIMEOUT)
    if err is not None:
        return _report([_finding("environment", f"python environment: {err}")])
    if not data["ok"]:
        return _report([_finding("environment", data["reason"])])
    interpreter = data["interpreter"]

    proc = _run([interpreter, "-c", f"import {module}"], code_dir, _TIMEOUT)
    if proc is None:
        return _report([_finding("import_error", "timeout")])
    if proc.returncode != 0:
        return _report([_finding("import_error", _last_line(proc.stderr))])

    comp_dir = repo_root / "specs" / "components" / slug
    comp_fm = _frontmatter(comp_dir / "component.md")

    findings = _check_dependencies(
        _parsed_files(code_dir), repo_root, tool_root, comp_fm, interpreter
    )
    if _implements_cli(comp_dir / "interface" / "library.md"):
        findings.extend(_check_cli(module, code_dir, interpreter))
    findings.extend(_check_assets(slug, repo_root, tool_root, code_dir, comp_fm))
    return _report(findings)
