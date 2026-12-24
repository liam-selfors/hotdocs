"""Verifier orchestrator: runs every verification gate against one component.

`verify` dispatches each acceptance criterion by its `kind`, runs the
interface drift check and the mutation score, and returns one
`VerificationReport`. `main` is the `hotdocs verify-component` CLI.
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import itertools
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, fields
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

_USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"

_LOAD_COUNTER = itertools.count()
_MISSING = object()
_NAME = r"[A-Za-z_][A-Za-z0-9_]*"
_CALLABLE_RE = re.compile(rf"({_NAME}(?:\.{_NAME})*)\(")
_ID_TAIL = r"[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?"
_AC_RE = re.compile(rf"^#\s+(AC-{_ID_TAIL})", re.M)
_COVERS_RE = re.compile(rf"Covers:\W*([RP]-{_ID_TAIL})")
_KIND_RE = re.compile(r"^[ \t*_>`]*Kind:[ \t*_`]*(compiled|generated-test|llm-judge)\b", re.M)
_REQ_RE = re.compile(rf"^(?:#+\s*|\*\*)?(R-{_ID_TAIL})\b", re.M)
_TYPE_RE = re.compile(rf"^# `({_NAME})`\s*$", re.M)
_JSON_RE = re.compile(r"^```json[ \t]*\n(.*?)^```", re.M | re.S)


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
        return {f.name: getattr(self, f.name) for f in fields(self)}


# ---------------------------------------------------------------- helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _rel(path, repo_root) -> str:
    return Path(os.path.relpath(path, repo_root)).as_posix()


def _test_filename(criterion_id: str) -> str:
    return "test_" + criterion_id.lower().replace("-", "_") + ".py"


def _tool_root():
    for parent in Path(os.path.abspath(__file__)).parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _module_path(directory: Path, module_name: str) -> Path:
    flat = directory / f"{module_name}.py"
    package = directory / module_name / "__init__.py"
    return package if not flat.is_file() and package.is_file() else flat


def _load_file(path: Path, module_name: str):
    load_name = f"_hotdocs_vo_{module_name}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(load_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[load_name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _loader(repo_root: Path):
    cache = {}

    def load(rel_dir: str, module_name: str):
        key = (str(repo_root), module_name)
        if key not in cache:
            directory = repo_root / rel_dir
            if not directory.is_dir():
                directory = _tool_root() / rel_dir
            cache[key] = _load_file(_module_path(directory, module_name), module_name)
        return cache[key]

    return load


# ---------------------------------------------------------------- corpus


def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    values = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                values[key.strip()] = value.strip()
    return values


def _gherkin(lines):
    for i, line in enumerate(lines):
        if line.strip() == "```gherkin":
            body = []
            for inner in lines[i + 1:]:
                if inner.strip().startswith("```"):
                    break
                body.append(inner)
            return "\n".join(body) + "\n"
    return None


def _criteria(spec_dir: Path, slug: str) -> list:
    found = []
    for path in sorted((spec_dir / "acceptance").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        covers = _COVERS_RE.search(text)
        kind = _KIND_RE.search(text, covers.end()).group(1)
        gherkin = _gherkin(lines)
        found.append({
            "id": _AC_RE.search(text).group(1),
            "covers": covers.group(1),
            "kind": kind,
            "rel": f"specs/components/{slug}/acceptance/{path.name}",
            "gherkin": gherkin,
            "freeform": gherkin is None,
            "screenshot": kind == "llm-judge"
            and any(line.startswith("Screenshots:") for line in lines),
        })
    return found


def _requirement_ids(spec_dir: Path) -> list:
    ids = []
    for path in sorted((spec_dir / "requirements").glob("*.md")):
        match = _REQ_RE.search(path.read_text(encoding="utf-8")) or re.fullmatch(
            rf"(R-{_ID_TAIL})", path.stem
        )
        if match and match.group(1) not in ids:
            ids.append(match.group(1))
    return ids


# ---------------------------------------------------------------- interface


def _param_names(text: str) -> list:
    parts, depth, quote, start, end = [], 0, None, 0, len(text)
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                end = i
                break
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:end])
    names = [re.split(r"[:=]", part)[0].strip().lstrip("*").strip() for part in parts]
    return [name for name in names if name and name != "/"]


def _callables(lines) -> list:
    found = []
    for i, line in enumerate(lines):
        match = _CALLABLE_RE.match(line)
        if match:
            rest = "\n".join(lines[i:])[match.end():]
            found.append((match.group(1), _param_names(rest)))
    return found


def _bare_block_callables(text: str) -> list:
    found = []
    in_fence = False
    block = None
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if in_fence:
                if block is not None:
                    found.extend(_callables(block))
                in_fence, block = False, None
            else:
                in_fence = True
                block = [] if line.strip() == "```" else None
        elif block is not None:
            block.append(line)
    return found


def _documented(interface_dir: Path, names) -> list:
    found = []
    for name in names:
        path = interface_dir / name
        if path.is_file():
            found.extend(_bare_block_callables(path.read_text(encoding="utf-8")))
    return found


def _drift_findings(spec_dir: Path, code_dir: Path, module_name: str, repo_root: Path) -> list:
    file = _module_path(code_dir, module_name)
    rel = _rel(file, repo_root)
    try:
        if not file.is_file():
            raise FileNotFoundError(str(file))
        module = _load_file(file, module_name)
    except Exception as exc:
        return [f"{rel} could not be loaded: {type(exc).__name__}"]
    findings = []
    for name, params in _documented(spec_dir / "interface", ("library.md", "cli.md")):
        documented = f"{name}({', '.join(params)}) is documented, but "
        obj = module
        for part in name.split("."):
            obj = getattr(obj, part, _MISSING)
            if obj is _MISSING:
                break
        finding = None
        if obj is _MISSING:
            finding = documented + f"{rel} does not define it"
        else:
            try:
                generated = [p.name for p in inspect.signature(obj).parameters.values()]
            except Exception:
                finding = documented + f"{name} in {rel} has no readable signature"
            else:
                if generated != params:
                    finding = documented + f"{rel} defines {name}({', '.join(generated)})"
        if finding is not None and finding not in findings:
            findings.append(finding)
    return findings


def _json_keys(text: str) -> list:
    match = _JSON_RE.search(text)
    try:
        value = json.loads(match.group(1)) if match else None
    except ValueError:
        value = None
    return list(value) if isinstance(value, dict) else []


def _surface(compiler, spec_dir: Path, module_name: str):
    functions = {}
    for name, params in _documented(spec_dir / "interface", ("library.md",)):
        functions[name] = params
    types = {}
    for path in sorted((spec_dir / "interface" / "data").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        match = _TYPE_RE.search(text)
        if match:
            types[match.group(1)] = _json_keys(text)
    return compiler.InterfaceSurface(functions=functions, types=types, module_name=module_name)


# ---------------------------------------------------------------- test runs


def _kill(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _descendants(pid: int) -> list:
    out = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in out.split("\n"):
        parts = line.split()
        if len(parts) == 2:
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found, stack = [], [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found


def _kill_tree(pid: int) -> None:
    for child in _descendants(pid):
        _kill(child)
    _kill(pid)


def _marked_processes():
    me = os.getuid()
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-A", "-E", "-o", "pid=,uid=,command="],
            capture_output=True, text=True, errors="replace",
        ).stdout
        for line in out.split("\n"):
            parts = line.split(None, 2)
            if len(parts) == 3 and parts[1] == str(me):
                match = re.search(r"(?:^|\s)HOTDOCS_RUNS=(\S*)", parts[2])
                if match:
                    yield int(parts[0]), match.group(1)
        return
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            if os.stat(f"/proc/{entry}").st_uid != me:
                continue
            with open(f"/proc/{entry}/environ", "rb") as handle:
                data = handle.read()
        except OSError:
            continue
        for item in data.split(b"\0"):
            if item.startswith(b"HOTDOCS_RUNS="):
                yield int(entry), item[len(b"HOTDOCS_RUNS="):].decode("utf-8", "replace")


def _kill_marked(token: str, run_pid: int) -> None:
    for pid, runs in _marked_processes():
        if token in runs.split(":") and pid not in (run_pid, os.getpid()):
            _kill(pid)


def _run_pytest(targets, code_dir: Path, ctx: dict):
    token = secrets.token_hex(16)
    env = dict(os.environ)
    env.update(ctx["env"])
    env["PYTHONPATH"] = os.pathsep.join([str(code_dir), *ctx["path_tail"]])
    inherited = os.environ.get("HOTDOCS_RUNS")
    env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    timeout = DEFAULT_TEST_TIMEOUT
    command = [
        ctx["interpreter"], "-m", "pytest", "-vv", "-p", "no:cacheprovider",
        *ctx["pytest_args"], *targets,
    ]
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(
            command, cwd=str(ctx["repo_root"]), env=env, stdout=out,
            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
        )
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc.pid)
            proc.wait()
            code = None
        _kill_marked(token, proc.pid)
        out.seek(0)
        text = out.read().decode("utf-8", "replace")
    return code, text, timeout


def _compared(line: str):
    if not line.startswith("assert "):
        return None
    body = line[len("assert "):]
    for op, needle_left in ((" == ", False), (" in ", True)):
        start = body.find(op)
        while start != -1:
            try:
                left = ast.literal_eval(body[:start])
                right = ast.literal_eval(body[start + len(op):])
            except Exception:
                start = body.find(op, start + 1)
                continue
            return (left, right) if needle_left else (right, left)
    return None


def _failure_detail(text: str, code) -> dict:
    errors = [line[1:].strip() for line in text.splitlines() if line.startswith("E ")]
    expected = actual = None
    for line in errors:
        compared = _compared(line.removeprefix("AssertionError: "))
        if compared is not None:
            expected, actual = compared
            break
    message = (
        errors[0].removeprefix("AssertionError: ") if errors
        else f"pytest exited with code {code}"
    )
    return {"message": message, "expected": expected, "actual": actual}


def _outcome(code, text: str, timeout) -> dict:
    if code == 0:
        return {"result": "pass"}
    if code is None:
        detail = {
            "message": f"test timed out after {timeout} seconds",
            "expected": None, "actual": None,
        }
    else:
        detail = _failure_detail(text, code)
    origin = "test" if "DriverMisuse: " in text else "implementation"
    return {"result": "fail", "failure_detail": detail, "failure_origin": origin}


def _fail(message, origin: str) -> dict:
    return {
        "result": "fail",
        "failure_detail": {"message": message, "expected": None, "actual": None},
        "failure_origin": origin,
    }


def _guarded(rec: dict, handler) -> None:
    try:
        rec["entry"].update(handler())
    except Exception as exc:
        rec["path"] = None
        rec["entry"].update(_fail(
            f"{rec['crit']['rel']}: {type(exc).__name__}: {exc}", "environment"
        ))


# ---------------------------------------------------------------- handlers


def _handle_compiled(rec: dict, ctx: dict) -> dict:
    crit = rec["crit"]
    compiler = ctx["load"]("pipeline/criterion-compiler", "criterion_compiler")
    parsed = compiler.ParsedCriterion(
        criterion_id=crit["id"], covers=crit["covers"], kind=crit["kind"],
        gherkin=crit["gherkin"] or "", file=crit["rel"],
    )
    compiled = compiler.compile_criterion(
        parsed, _surface(compiler, ctx["spec_dir"], ctx["module_name"])
    )
    if _get(compiled, "status") != "compiled":
        return _fail(_get(compiled, "message"), "implementation")
    test_file = (
        ctx["repo_root"] / "verification" / ctx["slug"] / "compiled" / _test_filename(crit["id"])
    )
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(_get(compiled, "source"), encoding="utf-8")
    return _outcome(*_run_pytest([str(test_file)], ctx["code_dir"], ctx))


def _handle_generated(rec: dict, ctx: dict) -> dict:
    crit = rec["crit"]
    supply_module = ctx["load"]("gen/test-supply", "test_supply")
    supplied = supply_module.supply(
        ctx["component_id"], crit["id"], ctx["repo_root"],
        test_author=ctx["test_author"], interpreter=ctx["interpreter"],
        assets=ctx["asset_paths"], drivers=ctx["driver_fixtures"],
    )
    extra = {}
    if _get(supplied, "authored"):
        extra["test_authoring"] = _get(supplied, "test_authoring")
    if _get(supplied, "failure_origin") == "test":
        failed = _fail(_get(supplied, "failure_message"), "test")
        return {"result": failed.pop("result"), **extra, **failed}
    path = str(Path(ctx["repo_root"], _get(supplied, "path")))
    outcome = _outcome(*_run_pytest([path], ctx["code_dir"], ctx))
    if outcome.get("failure_origin") == "test":
        supply_module.discard(ctx["component_id"], crit["id"], ctx["repo_root"])
    rec["path"] = path
    return {"result": outcome.pop("result"), **extra, **outcome}


def _handle_sealed(rec: dict, ctx: dict) -> dict:
    prefix = "test_" + rec["crit"]["id"].lower().replace("-", "_")
    targets = []
    for path in sorted((ctx["repo_root"] / "verification" / ctx["slug"]).glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                node.name == prefix or node.name.startswith(prefix + "_")
            ):
                targets.append(f"{path}::{node.name}")
    if not targets:
        return _fail("no characterization test", "test")
    return _outcome(*_run_pytest(targets, ctx["code_dir"], ctx))


def _handle_faulty(rec: dict, ctx: dict) -> dict:
    supply_module = ctx["load"]("gen/test-supply", "test_supply")
    supply_module.discard(ctx["component_id"], rec["crit"]["id"], ctx["repo_root"])
    return _fail("test fails in the mutation sandbox", "test")


def _judged(rec: dict, judge, ctx: dict) -> dict:
    if judge is None:
        return {"result": "skipped", "rationale": None}
    assembler = ctx["load"]("gen/spec-bundle-assembler", "spec_bundle_assembler")
    outcome = judge(
        assembler.assemble_criterion(ctx["component_id"], rec["crit"]["id"], ctx["repo_root"])
    )
    value = _get(outcome, "result", _get(outcome, "verdict", outcome))
    result = "pass" if value is True or value == "pass" else "fail"
    return {"result": result, "rationale": _get(outcome, "rationale")}


# ---------------------------------------------------------------- verify


def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    repo_root = Path(os.path.abspath(repo_root))
    slug = component_id.removeprefix("comp-")
    module_name = slug.replace("-", "_")
    spec_dir = repo_root / "specs" / "components" / slug
    front = _frontmatter(spec_dir / "component.md")
    sealed = front.get("sealed") == "true" and bool(front.get("source_path"))
    load = _loader(repo_root)
    criteria = _criteria(spec_dir, slug)
    records = [
        {"crit": c, "entry": {"id": c["id"], "covers": c["covers"], "kind": c["kind"]}, "path": None}
        for c in criteria
    ]
    runnable = [rec for rec in records if rec["crit"]["kind"] != "llm-judge"]
    ctx = {
        "load": load, "repo_root": repo_root, "slug": slug, "module_name": module_name,
        "spec_dir": spec_dir, "component_id": component_id, "test_author": test_author,
    }

    score = error = threshold = mutants = killed = None
    survivors, assets, drivers = [], [], []
    mutation_failed = False

    if sealed:
        source_path = front["source_path"]
        code_dir = repo_root / source_path
        if code_dir.is_dir():
            findings = _drift_findings(spec_dir, code_dir, module_name, repo_root)
        else:
            findings = [f"{source_path} does not exist"]
        ctx.update(code_dir=code_dir, interpreter=sys.executable, pytest_args=[], path_tail=[], env={})
        for rec in runnable:
            _guarded(rec, lambda rec=rec: _handle_sealed(rec, ctx))
        for rec in records:
            if rec["crit"]["kind"] == "llm-judge":
                rec["entry"].update(_judged(rec, judge, ctx))
    else:
        code_dir = repo_root / "gen" / slug
        findings = _drift_findings(spec_dir, code_dir, module_name, repo_root)
        environment = load("gen/run-environment", "run_environment").prepare(component_id, repo_root)
        ok = bool(_get(environment, "ok"))
        try:
            assets = list(_get(environment, "assets"))
            drivers = list(_get(environment, "drivers"))
            if ok:
                ctx.update(
                    code_dir=code_dir,
                    interpreter=_get(environment, "interpreter"),
                    pytest_args=list(_get(environment, "pytest_args")()),
                    path_tail=[str(_get(environment, "plugin_dir"))],
                    env=dict(_get(environment, "env_for")(code_dir)),
                    asset_paths=[_get(asset, "path") for asset in assets[1:]],
                    driver_fixtures=list(_get(environment, "driver_fixtures")()),
                )
                for rec in runnable:
                    if rec["crit"]["kind"] == "generated-test":
                        _guarded(rec, lambda rec=rec: _handle_generated(rec, ctx))
                    else:
                        _guarded(rec, lambda rec=rec: _handle_compiled(rec, ctx))
            else:
                for rec in runnable:
                    rec["entry"].update(_fail(_get(environment, "failure_message"), "environment"))
            for rec in records:
                if rec["crit"]["kind"] == "llm-judge":
                    rec["entry"].update(_judged(rec, judge, ctx))
            if ok:
                tests = [
                    rec["path"] for rec in runnable
                    if rec["crit"]["kind"] == "generated-test" and rec["entry"]["result"] == "pass"
                ]
                scored = load("gen/mutation-scorer", "mutation_scorer").score(
                    component_id, repo_root, tests, environment
                )
                faulty = list(_get(scored, "faulty_tests"))
                for rec in runnable:
                    if rec["path"] in faulty:
                        _guarded(rec, lambda rec=rec: _handle_faulty(rec, ctx))
                score = _get(scored, "mutation_score")
                error = _get(scored, "mutation_error")
                survivors = list(_get(scored, "survivors"))
                needed = 0.9 if any(
                    c["kind"] == "generated-test" and c["freeform"] for c in criteria
                ) else 0.8
                if score is not None:
                    threshold = needed
                    mutants = _get(scored, "mutants")
                    killed = _get(scored, "killed")
                mutation_failed = error is not None or (score is not None and score < needed)
        finally:
            if ok:
                _get(environment, "close")()

    requirement_results = {}
    for rid in _requirement_ids(spec_dir):
        covering = [rec["entry"]["result"] for rec in records if rec["crit"]["covers"] == rid]
        requirement_results[rid] = "pass" if all(r == "pass" for r in covering) else "fail"

    drift = bool(findings)
    failed = drift or mutation_failed or any(
        rec["entry"]["result"] == "fail" and not rec["crit"]["screenshot"] for rec in records
    )
    return VerificationReport(
        component_id=component_id,
        criteria=[rec["entry"] for rec in records],
        requirement_results=requirement_results,
        interface_drift=drift,
        interface_drift_findings=findings,
        mutation_score=score,
        mutation_error=error,
        mutation_threshold=threshold,
        mutation_mutants=mutants,
        mutation_killed=killed,
        mutation_survivors=survivors,
        assets=assets,
        drivers=drivers,
        overall="fail" if failed else "pass",
    )


# ---------------------------------------------------------------- CLI


def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    component_id = None
    options = {"--repo-root": ".", "--format": "text"}
    i = 0
    while i < len(args):
        token = args[i]
        name, sep, value = token.partition("=")
        if name in options:
            if not sep:
                if i + 1 >= len(args):
                    return _usage(f"{name} requires a value")
                i += 1
                value = args[i]
            options[name] = value
        elif token.startswith("-") or component_id is not None:
            return _usage(f"unknown argument: {token}")
        else:
            component_id = token
        i += 1
    if component_id is None:
        return _usage("missing <component-id>")
    if options["--format"] not in ("json", "text"):
        return _usage(f"invalid --format: {options['--format']}")
    repo_root = Path(options["--repo-root"])
    slug = component_id.removeprefix("comp-")
    if not (repo_root / "specs" / "components" / slug / "component.md").is_file():
        return _usage(f"no specs/components/{slug}/component.md")
    report = verify(component_id, repo_root)
    if options["--format"] == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{report.component_id}: {report.overall}")
        for criterion in report.criteria:
            print(f"  {criterion['id']}: {criterion['result']}")
        for finding in report.interface_drift_findings:
            print(f"  interface drift: {finding}")
    return 0 if report.overall == "pass" else 1
