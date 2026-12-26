"""Verifier orchestrator: runs every verification gate against one
component's generated output and produces one ``VerificationReport``."""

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
from dataclasses import asdict, dataclass
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

USAGE = (
    "usage: hotdocs verify-component <component-id> "
    "[--repo-root=<dir>] [--format=json|text]"
)

_ID_RE = re.compile(r"^#\s+(AC-[A-Z0-9-]*[A-Z0-9][a-z]?)(?![A-Za-z0-9-])", re.M)
_COVERS_RE = re.compile(r"Covers:[\s*`]*([RP]-[A-Za-z0-9-]*[A-Za-z0-9])")
_KIND_RE = re.compile(r"\bKind:[\s*`]*(compiled|generated-test|llm-judge)\b")
_GHERKIN_RE = re.compile(r"^\s*```gherkin\s*$", re.M)
_SCREENSHOT_RE = re.compile(r"^Screenshots:", re.M)
_DOC_LINE_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\(")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_E_LINE_RE = re.compile(r"^E\s+(.*\S)", re.M)
_RUNS_RE = re.compile(r"(?:^|\s)HOTDOCS_RUNS=(\S*)")

_MISSING = object()

_DEPENDENCY_DIRS = {
    "run_environment": "gen/run-environment",
    "test_supply": "gen/test-supply",
    "mutation_scorer": "gen/mutation-scorer",
    "spec_bundle_assembler": "gen/spec-bundle-assembler",
    "criterion_compiler": "pipeline/criterion-compiler",
}


@dataclass
class VerificationReport:
    component_id: str
    criteria: list
    requirement_results: dict
    interface_drift: bool
    interface_drift_findings: list
    mutation_score: float | None
    mutation_error: str | None
    mutation_threshold: float | None
    mutation_mutants: int | None
    mutation_killed: int | None
    mutation_survivors: list
    assets: list
    drivers: list
    overall: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class _Criterion:
    id: str
    covers: str
    kind: str
    file: Path
    freeform: bool
    screenshot: bool


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


# ---------------------------------------------------------------- loading


def _tool_root() -> Path:
    here = Path(os.path.abspath(__file__))
    return next(p.parent for p in here.parents if p.name == "gen")


def _module_file(directory: Path, module_name: str) -> Path:
    flat = directory / f"{module_name}.py"
    package = directory / module_name / "__init__.py"
    return flat if flat.exists() or not package.exists() else package


def _load_path(path: Path, module_name: str):
    digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
    load_name = f"_hotdocs_vo_{digest}_{module_name}"
    locations = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(
        load_name, path, submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[load_name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _load_dependency(repo_root: Path, rel_dir: str, module_name: str):
    directory = repo_root / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    return _load_path(_module_file(directory, module_name), module_name)


class _Deps:
    def __init__(self, repo_root: Path):
        self.repo_root = repo_root
        self.loaded = {}

    def load(self, name: str):
        if name not in self.loaded:
            self.loaded[name] = _load_dependency(
                self.repo_root, _DEPENDENCY_DIRS[name], name
            )
        return self.loaded[name]


# ---------------------------------------------------------------- corpus


def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    fields = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
    return fields


def _read_criteria(acceptance_dir: Path) -> list:
    criteria = []
    for path in sorted(acceptance_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        covers = _COVERS_RE.search(text)
        kind = _KIND_RE.search(text, covers.end())
        kind_value = kind.group(1) if kind else "compiled"
        criteria.append(
            _Criterion(
                id=_ID_RE.search(text).group(1),
                covers=covers.group(1),
                kind=kind_value,
                file=path,
                freeform=_GHERKIN_RE.search(text) is None,
                screenshot=kind_value == "llm-judge"
                and _SCREENSHOT_RE.search(text) is not None,
            )
        )
    return criteria


def _requirement_ids(requirements_dir: Path) -> list:
    return [
        p.stem for p in sorted(requirements_dir.glob("*.md")) if p.stem.startswith("R-")
    ]


# ---------------------------------------------------------------- drift


def _param_names(rest: str) -> list:
    depth = 1
    pieces = []
    current = []
    for ch in rest:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                break
        elif ch == "," and depth == 1:
            pieces.append("".join(current))
            current = []
            continue
        current.append(ch)
    pieces.append("".join(current))
    names = []
    for piece in pieces:
        match = _IDENT_RE.match(piece.strip().lstrip("*"))
        if match:
            names.append(match.group())
    return names


def _documented_callables(text: str) -> list:
    blocks = []
    current = None
    is_doc = False
    for line in text.splitlines():
        stripped = line.strip()
        if current is None:
            if stripped.startswith("```"):
                current = []
                is_doc = stripped == "```"
        elif stripped.startswith("```"):
            if is_doc:
                blocks.append(current)
            current = None
        else:
            current.append(line)
    found = []
    for block in blocks:
        for index, line in enumerate(block):
            match = _DOC_LINE_RE.match(line)
            if match:
                rest = "\n".join(block[index:])[match.end():]
                found.append((match.group()[:-1], _param_names(rest)))
    return found


def _rel(path: Path, repo_root: Path) -> str:
    return Path(os.path.relpath(path, repo_root)).as_posix()


def _drift(repo_root: Path, code_dir: Path, module_name: str, interface_dir: Path) -> list:
    documented = []
    for doc in ("library.md", "cli.md"):
        path = interface_dir / doc
        if path.exists():
            documented.extend(_documented_callables(path.read_text(encoding="utf-8")))
    target = _module_file(code_dir, module_name)
    file = _rel(target, repo_root)
    try:
        module = _load_path(target, module_name)
    except Exception as exc:
        return [f"{file} could not be loaded: {type(exc).__name__}"]
    findings = []
    for name, params in documented:
        prefix = f"{name}({', '.join(params)}) is documented, but "
        obj = module
        for part in name.split("."):
            obj = getattr(obj, part, _MISSING)
            if obj is _MISSING:
                break
        if obj is _MISSING:
            finding = prefix + f"{file} does not define it"
        else:
            try:
                generated = list(inspect.signature(obj).parameters)
            except Exception:
                generated = None
            if generated is None:
                finding = prefix + f"{name} in {file} has no readable signature"
            elif generated == params:
                continue
            else:
                finding = prefix + f"{file} defines {name}({', '.join(generated)})"
        if finding not in findings:
            findings.append(finding)
    return findings


# ---------------------------------------------------------------- runs


def _kill(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _descendants(pid: int) -> list:
    out = subprocess.run(
        ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True, errors="replace"
    ).stdout
    children = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found = []
    stack = [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found


def _marked_processes():
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-ww", "-U", str(os.getuid()), "-o", "pid=,command="],
            capture_output=True,
            text=True,
            errors="replace",
        ).stdout
        for line in out.splitlines():
            pid, _, rest = line.strip().partition(" ")
            for match in _RUNS_RE.finditer(rest):
                yield int(pid), match.group(1)
    else:
        uid = os.getuid()
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                if os.stat(f"/proc/{name}").st_uid != uid:
                    continue
                data = Path(f"/proc/{name}/environ").read_bytes()
            except OSError:
                continue
            for item in data.split(b"\0"):
                if item.startswith(b"HOTDOCS_RUNS="):
                    yield int(name), item[len(b"HOTDOCS_RUNS="):].decode("utf-8", "replace")


def _kill_marked(token: str, run_pid: int) -> None:
    for pid, runs in list(_marked_processes()):
        if token in runs.split(":") and pid not in (run_pid, os.getpid()):
            _kill(pid)


def _compared(lines: list):
    for line in lines:
        if not line.startswith("assert "):
            continue
        body = line[len("assert "):]
        for op in (" == ", " in "):
            start = 0
            while True:
                index = body.find(op, start)
                if index == -1:
                    break
                try:
                    left = ast.literal_eval(body[:index])
                    right = ast.literal_eval(body[index + len(op):])
                except Exception:
                    start = index + 1
                    continue
                return (right, left) if op == " == " else (left, right)
    return None, None


def _failure_from_output(output: str):
    lines = [m.group(1).removeprefix("AssertionError: ") for m in _E_LINE_RE.finditer(output)]
    nonblank = [line.strip() for line in output.splitlines() if line.strip()]
    misuse = next((line for line in lines if "DriverMisuse: " in line), None)
    message = misuse or (lines or nonblank[-1:] or ["test run failed"])[0]
    expected, actual = _compared(lines)
    return message, expected, actual


def _run_pytest(targets: list, interpreter: str, pytest_args: list, env: dict, cwd: Path):
    timeout = DEFAULT_TEST_TIMEOUT
    token = secrets.token_hex(16)
    env = dict(env)
    inherited = env.get("HOTDOCS_RUNS")
    env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    cmd = [interpreter, "-m", "pytest", *pytest_args, "-vv", "-p", "no:cacheprovider", *targets]
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        timed_out = False
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            for pid in _descendants(proc.pid):
                _kill(pid)
            proc.kill()
            proc.wait()
        _kill_marked(token, proc.pid)
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    if timed_out:
        return False, f"test run timed out after {timeout:g} seconds", None, None
    if proc.returncode == 0:
        return True, "", None, None
    message, expected, actual = _failure_from_output(output)
    return False, message, expected, actual


def _fail(entry: dict, origin: str, message, expected=None, actual=None) -> None:
    entry["result"] = "fail"
    entry["failure_origin"] = origin
    entry["failure_detail"] = {"message": message, "expected": expected, "actual": actual}


def _record(entry: dict, outcome) -> bool:
    passed, message, expected, actual = outcome
    if passed:
        entry["result"] = "pass"
        return True
    origin = "test" if "DriverMisuse: " in message else "implementation"
    _fail(entry, origin, message, expected, actual)
    return False


def _characterization_targets(files: list, criterion_id: str) -> list:
    base = "test_" + criterion_id.lower().replace("-", "_")
    pattern = re.compile(re.escape(base) + r"(_.+)?")
    targets = []
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and pattern.fullmatch(
                node.name
            ):
                targets.append(f"{path}::{node.name}")
    return targets


# ---------------------------------------------------------------- verify


def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    repo_root = Path(repo_root).absolute()
    slug = component_id.removeprefix("comp-")
    module_name = slug.replace("-", "_")
    comp_dir = repo_root / "specs" / "components" / slug
    fields = _frontmatter((comp_dir / "component.md").read_text(encoding="utf-8"))
    source_path = fields.get("source_path", "").strip("'\"")
    sealed = fields.get("sealed", "").lower() == "true" and bool(source_path)
    criteria = _read_criteria(comp_dir / "acceptance")
    requirement_ids = _requirement_ids(comp_dir / "requirements")
    deps = _Deps(repo_root)

    entries = [
        {"id": c.id, "covers": c.covers, "kind": c.kind, "result": None} for c in criteria
    ]
    passed_files = {}
    mutation_score = None
    mutation_error = None
    mutation_threshold = None
    mutation_mutants = None
    mutation_killed = None
    mutation_survivors = []

    def exception_message(crit: _Criterion, exc: Exception) -> str:
        return (
            f"specs/components/{slug}/acceptance/{crit.file.name}: "
            f"{type(exc).__name__}: {exc}"
        )

    def run_handlers(handler) -> None:
        for crit, entry in zip(criteria, entries):
            if crit.kind == "llm-judge":
                continue
            try:
                handler(crit, entry)
            except Exception as exc:
                _fail(entry, "environment", exception_message(crit, exc))
                passed_files.pop(crit.id, None)

    def judge_all() -> None:
        for crit, entry in zip(criteria, entries):
            if crit.kind != "llm-judge":
                continue
            if judge is None:
                entry["result"] = "skipped"
                entry["rationale"] = None
                continue
            bundle = deps.load("spec_bundle_assembler").assemble_criterion(
                component_id, crit.id, repo_root
            )
            outcome = judge(bundle)
            raw = _get(outcome, "result")
            if raw is None:
                raw = _get(outcome, "verdict")
            if raw is None:
                raw = outcome
            entry["result"] = "pass" if raw is True or str(raw).lower() == "pass" else "fail"
            entry["rationale"] = _get(outcome, "rationale")

    if sealed:
        code_dir = repo_root / source_path
        assets = []
        drivers = []
        run_env = {**os.environ, "PYTHONPATH": str(code_dir), "PYTHONDONTWRITEBYTECODE": "1"}

        def sealed_handler(crit: _Criterion, entry: dict) -> None:
            files = sorted((repo_root / "verification" / slug).glob("test_*.py"))
            targets = _characterization_targets(files, crit.id)
            if not targets:
                _fail(entry, "test", "no characterization test")
                return
            _record(entry, _run_pytest(targets, sys.executable, [], run_env, repo_root))

        run_handlers(sealed_handler)
        judge_all()
        if code_dir.is_dir():
            findings = _drift(repo_root, code_dir, module_name, comp_dir / "interface")
        else:
            findings = [f"{source_path} does not exist"]
    else:
        code_dir = repo_root / "gen" / slug
        environment = deps.load("run_environment").prepare(component_id, repo_root)
        assets = list(_get(environment, "assets"))
        drivers = list(_get(environment, "drivers"))
        if not _get(environment, "ok"):
            message = _get(environment, "failure_message")
            for crit, entry in zip(criteria, entries):
                if crit.kind != "llm-judge":
                    _fail(entry, "environment", message)
            judge_all()
        else:
            try:
                interpreter = _get(environment, "interpreter")
                plugin_dir = _get(environment, "plugin_dir")
                pytest_args = list(_get(environment, "pytest_args")())
                driver_fixtures = list(_get(environment, "driver_fixtures")())
                asset_paths = [_get(a, "path") for a in assets[1:]]
                run_env = {
                    **os.environ,
                    **_get(environment, "env_for")(code_dir),
                    "PYTHONPATH": f"{code_dir}{os.pathsep}{plugin_dir}",
                    "PYTHONDONTWRITEBYTECODE": "1",
                }
                compile_state = {}

                def compiled_outputs() -> list:
                    if "value" not in compile_state:
                        try:
                            report = deps.load("criterion_compiler").compile(
                                component_id, repo_root
                            )
                            compile_state["value"] = list(_get(report, "outputs"))
                        except Exception as exc:
                            compile_state["value"] = exc
                    if isinstance(compile_state["value"], Exception):
                        raise compile_state["value"]
                    return compile_state["value"]

                def run(targets: list):
                    return _run_pytest(targets, interpreter, pytest_args, run_env, repo_root)

                def handler(crit: _Criterion, entry: dict) -> None:
                    if crit.kind == "compiled":
                        output = next(
                            o for o in compiled_outputs() if _get(o, "criterion_id") == crit.id
                        )
                        if _get(output, "status") != "compiled":
                            _fail(entry, "implementation", _get(output, "message"))
                            return
                        _record(entry, run([str(repo_root / _get(output, "file"))]))
                        return
                    supply_module = deps.load("test_supply")
                    supplied = supply_module.supply(
                        component_id,
                        crit.id,
                        repo_root,
                        test_author=test_author,
                        interpreter=interpreter,
                        assets=asset_paths,
                        drivers=driver_fixtures,
                    )
                    if _get(supplied, "authored"):
                        authoring = _get(supplied, "test_authoring")
                        entry["test_authoring"] = {
                            key: _get(authoring, key)
                            for key in ("model", "seed", "prompt_version", "cache_hit")
                        }
                    if _get(supplied, "failure_origin") == "test":
                        _fail(entry, "test", _get(supplied, "failure_message"))
                        return
                    path = str(_get(supplied, "path"))
                    if _record(entry, run([path])):
                        passed_files[crit.id] = path
                    elif entry["failure_origin"] == "test":
                        supply_module.discard(component_id, crit.id, repo_root)

                run_handlers(handler)
                judge_all()

                tests = [passed_files[c.id] for c in criteria if c.id in passed_files]
                result = deps.load("mutation_scorer").score(
                    component_id, repo_root, tests, environment
                )
                mutation_score = _get(result, "mutation_score")
                mutation_error = _get(result, "mutation_error")
                mutation_survivors = list(_get(result, "survivors"))
                faulty = list(_get(result, "faulty_tests"))
                faulty_output = _get(result, "faulty_output")
                for crit, entry in zip(criteria, entries):
                    path = passed_files.get(crit.id)
                    if path is None or path not in faulty:
                        continue
                    try:
                        text = _get(faulty_output, path)
                        text = text if isinstance(text, str) else "\n".join(text)
                        _fail(entry, "test", "test fails in the mutation sandbox: " + text)
                        deps.load("test_supply").discard(component_id, crit.id, repo_root)
                    except Exception as exc:
                        _fail(entry, "environment", exception_message(crit, exc))
                if mutation_score is not None:
                    freeform = any(c.freeform for c in criteria if c.kind == "generated-test")
                    mutation_threshold = 0.9 if freeform else 0.8
                    mutation_mutants = _get(result, "mutants")
                    mutation_killed = _get(result, "killed")
            finally:
                _get(environment, "close")()
        findings = _drift(repo_root, code_dir, module_name, comp_dir / "interface")

    requirement_results = {}
    for rid in requirement_ids:
        covering = [e["result"] for e in entries if e["covers"] == rid]
        requirement_results[rid] = "pass" if all(r == "pass" for r in covering) else "fail"

    criterion_failed = any(
        entry["result"] == "fail" and not crit.screenshot
        for crit, entry in zip(criteria, entries)
    )
    mutation_failed = mutation_error is not None or (
        mutation_score is not None and mutation_score < mutation_threshold
    )
    failed = criterion_failed or bool(findings) or mutation_failed

    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=requirement_results,
        interface_drift=bool(findings),
        interface_drift_findings=findings,
        mutation_score=mutation_score,
        mutation_error=mutation_error,
        mutation_threshold=mutation_threshold,
        mutation_mutants=mutation_mutants,
        mutation_killed=mutation_killed,
        mutation_survivors=mutation_survivors,
        assets=assets,
        drivers=drivers,
        overall="fail" if failed else "pass",
    )


# ---------------------------------------------------------------- CLI


def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    component_id = None
    repo_root = "."
    fmt = "text"
    index = 0
    while index < len(args):
        token = args[index]
        name, eq, value = token.partition("=")
        if name in ("--repo-root", "--format"):
            if not eq:
                if index + 1 >= len(args):
                    return _usage(f"{name} needs a value")
                index += 1
                value = args[index]
            if name == "--repo-root":
                repo_root = value
            else:
                fmt = value
        elif token.startswith("-") or component_id is not None:
            return _usage(f"unknown argument: {token}")
        else:
            component_id = token
        index += 1
    if component_id is None:
        return _usage("missing <component-id>")
    if fmt not in ("json", "text"):
        return _usage(f"invalid --format: {fmt}")
    slug = component_id.removeprefix("comp-")
    if not (Path(repo_root) / "specs" / "components" / slug / "component.md").exists():
        return _usage(f"no specs/components/{slug}/component.md")
    report = verify(component_id, Path(repo_root))
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{report.component_id}: {report.overall}")
        for entry in report.criteria:
            print(f"  {entry['id']}: {entry['result']}")
        for finding in report.interface_drift_findings:
            print(f"  interface drift: {finding}")
    return 0 if report.overall == "pass" else 1
