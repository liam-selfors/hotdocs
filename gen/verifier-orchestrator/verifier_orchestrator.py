"""Verifier orchestrator: runs every verification gate against one component.

Dispatches each acceptance criterion by its ``kind`` (``compiled``,
``generated-test``, ``llm-judge``), scores mutation strength, checks the
interface for drift and produces one ``VerificationReport``.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import inspect
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

_USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"

_ASSEMBLER = ("gen/spec-bundle-assembler", "spec_bundle_assembler")
_RUN_ENVIRONMENT = ("gen/run-environment", "run_environment")
_TEST_SUPPLY = ("gen/test-supply", "test_supply")
_MUTATION_SCORER = ("gen/mutation-scorer", "mutation_scorer")
_COMPILER = ("pipeline/criterion-compiler", "criterion_compiler")

_HEADING = re.compile(r"^#\s+(AC-[A-Za-z0-9-]+)", re.M)
_COVERS = re.compile(r"Covers:[\s*`]*([RP]-[A-Za-z0-9-]+)")
_KIND = re.compile(r"^[*_]*Kind:[*_]*\s*`?(compiled|generated-test|llm-judge)", re.M)
_GHERKIN = re.compile(r"^```gherkin[ \t]*$", re.M)
_SCREENSHOTS = re.compile(r"^Screenshots:", re.M)
_CALLABLE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\(")
_TEST_FUNCTION = re.compile(r"^(?:async\s+)?def\s+(test_[A-Za-z0-9_]*)\s*\(", re.M)
_MISSING = object()


@dataclass
class VerificationReport:
    component_id: str
    criteria: list = field(default_factory=list)
    requirement_results: dict = field(default_factory=dict)
    interface_drift: bool = False
    interface_drift_findings: list = field(default_factory=list)
    mutation_score: float | None = None
    mutation_error: str | None = None
    mutation_threshold: float | None = None
    mutation_mutants: int | None = None
    mutation_killed: int | None = None
    mutation_survivors: list = field(default_factory=list)
    assets: list = field(default_factory=list)
    drivers: list = field(default_factory=list)
    overall: str = "fail"

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass
class _Criterion:
    id: str
    covers: str | None
    kind: str
    freeform: bool
    advisory: bool


def _get(obj, name, default=None):
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


# --------------------------------------------------------------------------
# Module loading
# --------------------------------------------------------------------------

def _tool_root() -> Path:
    here = Path(__file__).absolute()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parents[1])


def _module_file(base: Path, module_name: str) -> Path:
    flat = base / f"{module_name}.py"
    package = base / module_name / "__init__.py"
    return package if not flat.exists() and package.exists() else flat


def _load_module_file(path: Path):
    digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
    name = f"_verifier_orchestrator_{digest}_{path.parent.name if path.name == '__init__.py' else path.stem}"
    name = re.sub(r"[^A-Za-z0-9_]", "_", name)
    locations = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=locations)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root: Path, rel_dir: str, module_name: str):
    base = repo_root / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    return _load_module_file(_module_file(base, module_name))


class _Deps:
    """Dependencies loaded for one verification, keyed by (repo_root, module_name)."""

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
        self.loaded = {}

    def load(self, dep):
        rel_dir, module_name = dep
        key = (str(self.repo_root), module_name)
        if key not in self.loaded:
            self.loaded[key] = _load_dependency(self.repo_root, rel_dir, module_name)
        return self.loaded[key]


# --------------------------------------------------------------------------
# Corpus reading
# --------------------------------------------------------------------------

def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    out = {}
    if lines[:1] == ["---"]:
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                out[key.strip()] = value.strip().strip("\"'")
    return out


def _parse_criterion(path: Path) -> _Criterion:
    text = path.read_text(encoding="utf-8")
    heading = _HEADING.search(text)
    covers = _COVERS.search(text)
    kind = _KIND.search(text, covers.end() if covers else 0)
    return _Criterion(
        id=heading.group(1) if heading else path.stem,
        covers=covers.group(1) if covers else None,
        kind=kind.group(1) if kind else "compiled",
        freeform=_GHERKIN.search(text) is None,
        advisory=_SCREENSHOTS.search(text) is not None,
    )


def _criteria(acceptance_dir: Path) -> list:
    return [_parse_criterion(p) for p in sorted(acceptance_dir.glob("*.md"))]


# --------------------------------------------------------------------------
# Interface drift
# --------------------------------------------------------------------------

def _split_params(text: str) -> list:
    pieces, depth, current = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            pieces.append(current)
            current = ""
        else:
            current += ch
    pieces.append(current)
    names = []
    for piece in pieces:
        item = piece.strip()
        if item in ("", "*", "/"):
            continue
        names.append(re.split(r"[:=]", item.lstrip("*"), maxsplit=1)[0].strip())
    return names


def _closed_params(text: str):
    depth = 1
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return _split_params(text[:i])
    return None


def _documented_callables(text: str) -> list:
    found = []
    in_block = bare = False
    pending = None
    for line in text.splitlines():
        if line.startswith("```"):
            if not in_block:
                bare = line.strip() == "```"
            in_block = not in_block
            pending = None
            continue
        if not (in_block and bare):
            continue
        if pending is None:
            match = _CALLABLE.match(line)
            if not match:
                continue
            pending = (match.group(1), line[match.end():])
        else:
            pending = (pending[0], pending[1] + "\n" + line)
        params = _closed_params(pending[1])
        if params is not None:
            found.append((pending[0], params))
            pending = None
    return found


def _drift(repo_root: Path, code_dir: Path, module_name: str, interface_dir: Path) -> list:
    documented = []
    for name in ("library.md", "cli.md"):
        doc = interface_dir / name
        if doc.is_file():
            documented.extend(_documented_callables(doc.read_text(encoding="utf-8")))
    path = _module_file(code_dir, module_name)
    rel = Path(os.path.relpath(path, repo_root)).as_posix()
    try:
        module = _load_module_file(path)
    except (Exception, SystemExit) as exc:
        return [f"{rel} could not be loaded: {type(exc).__name__}"]
    findings = []
    for name, params in documented:
        shown = f"{name}({', '.join(params)})"
        obj = module
        for part in name.split("."):
            obj = getattr(obj, part, _MISSING)
            if obj is _MISSING:
                break
        if obj is _MISSING:
            finding = f"{shown} is documented, but {rel} does not define it"
        else:
            try:
                generated = list(inspect.signature(obj).parameters)
            except (TypeError, ValueError):
                finding = f"{shown} is documented, but {name} in {rel} has no readable signature"
            else:
                if generated == params:
                    continue
                finding = f"{shown} is documented, but {rel} defines {name}({', '.join(generated)})"
        if finding not in findings:
            findings.append(finding)
    return findings


# --------------------------------------------------------------------------
# Running tests
# --------------------------------------------------------------------------

def _kill_tree(pid: int) -> None:
    try:
        listing = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    except OSError:
        listing = ""
    children = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 2:
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    stack, descendants = [pid], []
    while stack:
        for child in children.get(stack.pop(), []):
            descendants.append(child)
            stack.append(child)
    for target in descendants + [pid]:
        try:
            os.kill(target, signal.SIGKILL)
        except OSError:
            pass


def _marked_pids(token: str) -> list:
    pids = []
    if sys.platform == "darwin":
        try:
            listing = subprocess.run(
                ["ps", "-E", "-x", "-o", "pid=,command="],
                capture_output=True, text=True, errors="replace",
            ).stdout
        except OSError:
            listing = ""
        for line in listing.splitlines():
            pid_text, _, rest = line.strip().partition(" ")
            values = re.findall(r"(?:^|\s)HOTDOCS_RUNS=(\S*)", rest)
            if any(token in value.split(":") for value in values):
                pids.append(int(pid_text))
        return pids
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            data = (entry / "environ").read_bytes()
        except OSError:
            continue
        for item in data.split(b"\0"):
            if item.startswith(b"HOTDOCS_RUNS=") and token in item[13:].decode("utf-8", "replace").split(":"):
                pids.append(int(entry.name))
    return pids


def _kill_marked(token: str, run_pid: int) -> None:
    for pid in _marked_pids(token):
        if pid in (run_pid, os.getpid()):
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _compared(errors: list):
    for line in errors:
        if not line.startswith("assert "):
            continue
        expr = line[len("assert "):]
        for op, needle_first in ((" == ", False), (" in ", True)):
            start = expr.find(op)
            while start >= 0:
                try:
                    left = ast.literal_eval(expr[:start])
                    right = ast.literal_eval(expr[start + len(op):])
                except Exception:
                    start = expr.find(op, start + 1)
                    continue
                return (left, right) if needle_first else (right, left)
        return None, None
    return None, None


def _failure_detail(output: str, returncode: int) -> dict:
    errors = [line[1:].strip() for line in output.splitlines() if line.startswith("E ")]
    expected, actual = _compared(errors)
    return {
        "message": errors[0] if errors else f"pytest exited with code {returncode}",
        "expected": expected,
        "actual": actual,
    }


def _run_pytest(cmd: list, cwd: Path, env: dict):
    timeout = DEFAULT_TEST_TIMEOUT
    token = secrets.token_hex(16)
    inherited = env.get("HOTDOCS_RUNS")
    env = dict(env, HOTDOCS_RUNS=f"{inherited}:{token}" if inherited else token)
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(
            cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
            stdout=out, stderr=subprocess.STDOUT,
        )
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(proc.pid)
            proc.wait()
        _kill_marked(token, proc.pid)
        out.seek(0)
        text = out.read().decode("utf-8", "replace")
    if timed_out:
        return False, {"message": f"timed out after {timeout} seconds", "expected": None, "actual": None}
    if proc.returncode == 0:
        return True, None
    return False, _failure_detail(text, proc.returncode)


def _entry(c: _Criterion, result: str) -> dict:
    return {"id": c.id, "covers": c.covers, "kind": c.kind, "result": result}


def _fail(entry: dict, message, origin: str) -> dict:
    entry["result"] = "fail"
    entry["failure_detail"] = {"message": message, "expected": None, "actual": None}
    entry["failure_origin"] = origin
    return entry


def _record_run(entry: dict, passed: bool, detail) -> str | None:
    """Record a run's outcome; return the failure origin, or None on pass."""
    if passed:
        entry["result"] = "pass"
        return None
    entry["result"] = "fail"
    entry["failure_detail"] = detail
    origin = "test" if "DriverMisuse: " in str(detail["message"]) else "implementation"
    entry["failure_origin"] = origin
    return origin


# --------------------------------------------------------------------------
# Criterion dispatch
# --------------------------------------------------------------------------

def _run_code_criteria(component_id, repo_root, criteria, entries, env, code_dir, deps, test_author):
    interpreter = _get(env, "interpreter")
    run_env = dict(os.environ)
    run_env.update(_get(env, "env_for")(code_dir))
    run_env["PYTHONPATH"] = os.pathsep.join([str(code_dir), str(_get(env, "plugin_dir"))])
    args = list(_get(env, "pytest_args")())
    asset_paths = [_get(a, "path") for a in list(_get(env, "assets", []))[1:]]
    fixtures = list(_get(env, "driver_fixtures")())
    passing = []
    with tempfile.TemporaryDirectory() as tmp:
        compiled = None
        for i, c in enumerate(criteria):
            entry = _entry(c, "pass")
            if c.kind == "compiled":
                if compiled is None:
                    report = deps.load(_COMPILER).compile(component_id, repo_root, out_dir=Path(tmp))
                    compiled = {_get(o, "criterion_id"): o for o in _get(report, "outputs", [])}
                output = compiled.get(c.id, {})
                if _get(output, "status") != "compiled":
                    entries[i] = _fail(entry, _get(output, "message", f"{c.id} was not compiled"), "test")
                    continue
                path = repo_root / _get(output, "file")
            elif c.kind == "generated-test":
                supplied = deps.load(_TEST_SUPPLY).supply(
                    component_id, c.id, repo_root, test_author=test_author,
                    interpreter=interpreter, assets=asset_paths, drivers=fixtures,
                )
                authoring = _get(supplied, "test_authoring")
                if authoring is not None:
                    entry["test_authoring"] = authoring
                if _get(supplied, "failure_origin") == "test":
                    entries[i] = _fail(entry, _get(supplied, "failure_message"), "test")
                    continue
                path = Path(_get(supplied, "path"))
            else:
                continue
            passed, detail = _run_pytest(
                [interpreter, "-m", "pytest", str(path), *args, "-vv"], repo_root, run_env,
            )
            origin = _record_run(entry, passed, detail)
            if origin == "test":
                deps.load(_TEST_SUPPLY).discard(component_id, c.id, repo_root)
            if passed and c.kind == "generated-test":
                passing.append((i, str(path)))
            entries[i] = entry
    return passing


def _characterization_tests(test_dir: Path) -> list:
    found = []
    for path in sorted(test_dir.glob("test_*.py")):
        for name in _TEST_FUNCTION.findall(path.read_text(encoding="utf-8")):
            found.append((path, name))
    return found


def _run_sealed_criteria(repo_root, slug, criteria, entries, source_dir):
    tests = _characterization_tests(repo_root / "verification" / slug)
    run_env = dict(os.environ, PYTHONPATH=str(source_dir))
    for i, c in enumerate(criteria):
        if c.kind == "llm-judge":
            continue
        entry = _entry(c, "pass")
        prefix = "test_" + c.id.lower().replace("-", "_")
        node_ids = [f"{path}::{name}" for path, name in tests
                    if name == prefix or name.startswith(prefix + "_")]
        if not node_ids:
            entries[i] = _fail(entry, "no characterization test", "test")
            continue
        passed, detail = _run_pytest([sys.executable, "-m", "pytest", *node_ids, "-vv"], repo_root, run_env)
        _record_run(entry, passed, detail)
        entries[i] = entry


def _judgment(outcome):
    if isinstance(outcome, (str, bool)):
        value, rationale = outcome, None
    else:
        value = _get(outcome, "result")
        if value is None:
            value = _get(outcome, "verdict")
        rationale = _get(outcome, "rationale")
    passed = value is True or str(value).strip().lower() == "pass"
    return ("pass" if passed else "fail"), rationale


def _judge_criteria(component_id, repo_root, criteria, entries, judge, deps):
    for i, c in enumerate(criteria):
        if c.kind != "llm-judge":
            continue
        entry = _entry(c, "skipped")
        entry["rationale"] = None
        if judge is not None:
            bundle = deps.load(_ASSEMBLER).assemble_criterion(component_id, c.id, repo_root)
            entry["result"], entry["rationale"] = _judgment(judge(bundle))
        entries[i] = entry


def _no_mutation() -> dict:
    return {"score": None, "error": None, "threshold": None, "mutants": None, "killed": None, "survivors": []}


def _mutation(component_id, repo_root, criteria, entries, env, passing, deps):
    result = deps.load(_MUTATION_SCORER).score(component_id, repo_root, [p for _, p in passing], env)
    faulty = {str(p) for p in _get(result, "faulty_tests", [])}
    for i, path in passing:
        if path in faulty:
            _fail(entries[i], "test fails in the mutation sandbox", "test")
            deps.load(_TEST_SUPPLY).discard(component_id, criteria[i].id, repo_root)
    score = _get(result, "mutation_score")
    threshold = 0.9 if any(c.kind == "generated-test" and c.freeform for c in criteria) else 0.8
    scored = score is not None
    return {
        "score": score,
        "error": _get(result, "mutation_error"),
        "threshold": threshold if scored else None,
        "mutants": _get(result, "mutants") if scored else None,
        "killed": _get(result, "killed") if scored else None,
        "survivors": list(_get(result, "survivors", [])),
    }


# --------------------------------------------------------------------------
# verify
# --------------------------------------------------------------------------

def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    repo_root = Path(repo_root).absolute()
    slug = component_id.removeprefix("comp-")
    module_name = slug.replace("-", "_")
    comp_dir = repo_root / "specs" / "components" / slug
    front = _frontmatter(comp_dir / "component.md")
    criteria = _criteria(comp_dir / "acceptance")
    entries = [None] * len(criteria)
    deps = _Deps(repo_root)
    mutation = _no_mutation()
    source_path = front.get("source_path")

    if front.get("sealed") == "true" and source_path:
        source_dir = repo_root / source_path
        _run_sealed_criteria(repo_root, slug, criteria, entries, source_dir)
        _judge_criteria(component_id, repo_root, criteria, entries, judge, deps)
        if source_dir.is_dir():
            findings = _drift(repo_root, source_dir, module_name, comp_dir / "interface")
        else:
            findings = [f"{source_path} does not exist"]
        assets, drivers = [], []
    else:
        env = deps.load(_RUN_ENVIRONMENT).prepare(component_id, repo_root)
        code_dir = repo_root / "gen" / slug
        ok = bool(_get(env, "ok"))
        try:
            if ok:
                passing = _run_code_criteria(
                    component_id, repo_root, criteria, entries, env, code_dir, deps, test_author,
                )
            else:
                for i, c in enumerate(criteria):
                    if c.kind != "llm-judge":
                        entries[i] = _fail(_entry(c, "fail"), _get(env, "failure_message"), "environment")
            _judge_criteria(component_id, repo_root, criteria, entries, judge, deps)
            if ok:
                mutation = _mutation(component_id, repo_root, criteria, entries, env, passing, deps)
        finally:
            _get(env, "close")()
        findings = _drift(repo_root, code_dir, module_name, comp_dir / "interface")
        assets = list(_get(env, "assets", []))
        drivers = list(_get(env, "drivers", []))

    requirement_results = {}
    for path in sorted((comp_dir / "requirements").glob("R-*.md")):
        covering = [e["result"] for e in entries if e["covers"] == path.stem]
        requirement_results[path.stem] = "pass" if all(r == "pass" for r in covering) else "fail"

    criterion_failed = any(
        e["result"] == "fail" and not (c.kind == "llm-judge" and c.advisory)
        for e, c in zip(entries, criteria)
    )
    mutation_failed = mutation["error"] is not None or (
        mutation["score"] is not None and mutation["score"] < mutation["threshold"]
    )
    overall = "fail" if criterion_failed or findings or mutation_failed else "pass"

    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=requirement_results,
        interface_drift=bool(findings),
        interface_drift_findings=findings,
        mutation_score=mutation["score"],
        mutation_error=mutation["error"],
        mutation_threshold=mutation["threshold"],
        mutation_mutants=mutation["mutants"],
        mutation_killed=mutation["killed"],
        mutation_survivors=mutation["survivors"],
        assets=assets,
        drivers=drivers,
        overall=overall,
    )


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    component_id = None
    options = {"--repo-root": ".", "--format": "text"}
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in options:
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = argv[i]
            options[name] = value
        elif token.startswith("-") or component_id is not None:
            return _usage_error(f"unknown argument: {token}")
        else:
            component_id = token
        i += 1
    if component_id is None:
        return _usage_error("missing <component-id>")
    fmt = options["--format"]
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(options["--repo-root"])
    slug = component_id.removeprefix("comp-")
    if not (repo_root / "specs" / "components" / slug / "component.md").is_file():
        return _usage_error(f"no specs/components/{slug}/component.md")
    report = verify(component_id, repo_root)
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2, default=str))
    else:
        lines = [f"{report.component_id}: {report.overall}"]
        lines += [f"  {c['id']}: {c['result']}" for c in report.criteria]
        lines += [f"  interface drift: {f}" for f in report.interface_drift_findings]
        print("\n".join(lines))
    return 0 if report.overall == "pass" else 1
