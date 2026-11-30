"""Verifier orchestrator: runs every verification gate for one component."""

import ast
import contextlib
import dataclasses
import importlib.util
import inspect
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@4.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"

_ID = re.compile(r"^# (AC-[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?)", re.M)
_COVERS = re.compile(r"Covers:\s*`?([RP]-[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?)")
_KIND = re.compile(r"^Kind:\s*`?(compiled|generated-test|llm-judge)", re.M)
_GHERKIN = re.compile(r"^```gherkin[ \t]*$", re.M)
_SCREENSHOTS = re.compile(r"^Screenshots:", re.M)
_CALL = re.compile(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\(")
_PARAM = re.compile(r"\s*\*{0,2}([A-Za-z_]\w*)")


@dataclass
class VerificationReport:
    component_id: str
    criteria: list
    requirement_results: dict
    interface_drift: bool
    mutation_score: object
    mutation_error: object
    assets: list
    drivers: list
    overall: str

    def to_dict(self):
        return dataclasses.asdict(self)


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


# ---------------------------------------------------------------- loading


def _tool_root():
    here = Path(os.path.abspath(__file__))
    return next(p for p in here.parents if p.name == "gen").parent


def _load_dir(directory, module_name):
    init = directory / module_name / "__init__.py"
    name = f"_verifier_orchestrator_{module_name}_{uuid.uuid4().hex}"
    if init.is_file():
        spec = importlib.util.spec_from_file_location(
            name, init, submodule_search_locations=[str(init.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, directory / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _dep(repo_root, rel, module_name):
    directory = repo_root / rel
    return _load_dir(directory if directory.is_dir() else _tool_root() / rel, module_name)


def _load_code(code_dir, slug):
    try:
        return _load_dir(code_dir, slug.replace("-", "_"))
    except Exception:
        return None


# ---------------------------------------------------------------- parsing


def _frontmatter(path):
    block = re.match(r"---[ \t]*\n(.*?)\n---", path.read_text(), re.S).group(1)
    return {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in block.splitlines())}


def _parse_criterion(path):
    text = path.read_text()
    covers = _COVERS.search(text)
    kind = _KIND.search(text, covers.end()).group(1)
    return {
        "id": _ID.search(text).group(1),
        "covers": covers.group(1),
        "kind": kind,
        "freeform": not _GHERKIN.search(text),
        "advisory": kind == "llm-judge" and bool(_SCREENSHOTS.search(text)),
    }


def _param_names(inner):
    parts, depth, cur = [], 0, ""
    for ch in inner:
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            depth += (ch in "([{") - (ch in ")]}")
            cur += ch
    parts.append(cur)
    return [m.group(1) for m in (_PARAM.match(p) for p in parts) if m]


def _block_callables(lines):
    found = []
    for i, line in enumerate(lines):
        m = _CALL.match(line)
        if m:
            rest = "\n".join(lines[i:])[m.end():]
            depth, j = 1, 0
            for j, ch in enumerate(rest):
                depth += (ch == "(") - (ch == ")")
                if depth == 0:
                    break
            found.append((m.group(1), _param_names(rest[:j])))
    return found


def _callables(text):
    found, block, bare = [], None, False
    for line in text.splitlines():
        if block is None:
            if line.strip().startswith("```"):
                block, bare = [], line.strip() == "```"
        elif line.strip().startswith("```"):
            if bare:
                found += _block_callables(block)
            block = None
        else:
            block.append(line)
    return found


def _documented(interface_dir):
    found = []
    for fname in ("library.md", "cli.md"):
        path = interface_dir / fname
        if path.is_file():
            found += _callables(path.read_text())
    return found


def _drift(module, documented):
    for name, params in documented:
        obj = module
        try:
            for part in name.split("."):
                obj = getattr(obj, part)
            actual = list(inspect.signature(obj).parameters)
        except (AttributeError, TypeError, ValueError):
            return True
        if actual != params:
            return True
    return False


# ---------------------------------------------------------------- running


def _kill_tree(proc):
    listing = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in listing.splitlines():
        pid, ppid = (int(x) for x in line.split())
        children.setdefault(ppid, []).append(pid)
    stack, found = [proc.pid], []
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    for pid in found:
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGKILL)
    proc.kill()
    proc.wait()


def _run(interpreter, args, repo_root, pythonpath, extra_env):
    timeout = DEFAULT_TEST_TIMEOUT
    env = {**os.environ, **extra_env, "PYTHONPATH": os.pathsep.join(pythonpath)}
    with tempfile.TemporaryFile(mode="w+", errors="replace") as out:
        proc = subprocess.Popen(
            [interpreter, "-m", "pytest", "-vv", *args],
            cwd=str(repo_root), env=env, stdout=out, stderr=subprocess.STDOUT,
        )
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            return None, f"E   test timed out after {timeout} seconds\n"
        out.seek(0)
        return code, out.read()


def _compared(body):
    for op, flip in ((" == ", False), (" in ", True)):
        for m in re.finditer(re.escape(op), body):
            try:
                left = ast.literal_eval(body[:m.start()])
                right = ast.literal_eval(body[m.end():])
            except Exception:
                continue
            return (left, right) if flip else (right, left)
    return None, None


def _detail(output, code):
    elines = [
        line[1:].strip().removeprefix("AssertionError: ")
        for line in output.splitlines() if line.startswith("E ")
    ]
    message = next(
        (line for line in elines if "DriverMisuse: " in line),
        next(iter(elines), f"pytest exited with code {code}"),
    )
    for line in elines:
        if line.startswith("assert "):
            return (message, *_compared(line[len("assert "):]))
    return message, None, None


def _fail(entry, message, origin, expected=None, actual=None):
    entry["result"] = "fail"
    entry["failure_detail"] = {"message": message, "expected": expected, "actual": actual}
    entry["failure_origin"] = origin


def _apply_run(entry, code, output):
    if code == 0:
        entry["result"] = "pass"
        return
    message, expected, actual = _detail(output, code)
    origin = "test" if "DriverMisuse: " in message else "implementation"
    _fail(entry, message, origin, expected, actual)


# ---------------------------------------------------------------- criteria


def _judge_all(crits, entries, judge, component_id, repo_root):
    pairs = [(c, e) for c, e in zip(crits, entries) if c["kind"] == "llm-judge"]
    assembler = (
        _dep(repo_root, "gen/spec-bundle-assembler", "spec_bundle_assembler")
        if judge is not None and pairs else None
    )
    for c, e in pairs:
        e["result"] = "skipped"
        e["rationale"] = None
        if judge is not None:
            outcome = judge(assembler.assemble_criterion(component_id, c["id"], repo_root))
            value = _get(outcome, "result", _get(outcome, "verdict", outcome))
            e["result"] = "pass" if value is True or value == "pass" else "fail"
            e["rationale"] = _get(outcome, "rationale")


def _sealed(repo_root, slug, code_dir, crits, entries):
    names = []
    for f in sorted((repo_root / "verification" / slug).glob("test_*.py")):
        for node in ast.parse(f.read_text()).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.append((node.name, f"{f}::{node.name}"))
    for c, e in zip(crits, entries):
        if c["kind"] != "llm-judge":
            prefix = "test_" + c["id"].lower().replace("-", "_")
            nodes = [nid for name, nid in names if name == prefix or name.startswith(prefix + "_")]
            if nodes:
                _apply_run(e, *_run(sys.executable, nodes, repo_root, [str(code_dir)], {}))
            else:
                _fail(e, "no characterization test", "implementation")


def _unsealed(component_id, repo_root, slug, crits, entries, judge, test_author, tmp):
    code_dir = repo_root / "gen" / slug
    env = _dep(repo_root, "gen/run-environment", "run_environment").prepare(component_id, repo_root)
    try:
        assets = list(_get(env, "assets"))
        drivers = list(_get(env, "drivers"))
        if not _get(env, "ok"):
            for c, e in zip(crits, entries):
                if c["kind"] != "llm-judge":
                    _fail(e, _get(env, "failure_message"), "environment")
            _judge_all(crits, entries, judge, component_id, repo_root)
            return None, None, assets, drivers
        interpreter = str(_get(env, "interpreter"))
        args = list(_get(env, "pytest_args")())
        pythonpath = [str(code_dir), str(_get(env, "plugin_dir"))]
        extra = dict(_get(env, "env_for")(code_dir))
        kinds = {c["kind"] for c in crits}
        outputs = {}
        if "compiled" in kinds:
            compiler = _dep(repo_root, "pipeline/criterion-compiler", "criterion_compiler")
            report = compiler.compile(component_id, repo_root, target="pytest", out_dir=Path(tmp))
            outputs = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
        supply = _dep(repo_root, "gen/test-supply", "test_supply") if "generated-test" in kinds else None
        asset_paths = [_get(a, "path") for a in assets[1:]]
        fixtures = list(_get(env, "driver_fixtures")())
        passed = []
        for c, e in zip(crits, entries):
            if c["kind"] == "compiled":
                o = outputs.get(c["id"], {"status": "error", "message": "criterion was not compiled"})
                if _get(o, "status") == "compiled":
                    path = str(repo_root / _get(o, "file"))
                    _apply_run(e, *_run(interpreter, args + [path], repo_root, pythonpath, extra))
                else:
                    _fail(e, _get(o, "message"), "implementation")
            elif c["kind"] == "generated-test":
                supplied = supply.supply(
                    component_id, c["id"], repo_root, test_author=test_author,
                    interpreter=interpreter, assets=asset_paths, drivers=fixtures,
                )
                authoring = _get(supplied, "test_authoring")
                if authoring is not None:
                    e["test_authoring"] = {
                        k: _get(authoring, k) for k in ("model", "seed", "prompt_version", "cache_hit")
                    }
                if _get(supplied, "failure_origin") == "test":
                    _fail(e, _get(supplied, "failure_message"), "test")
                else:
                    path = str(_get(supplied, "path"))
                    _apply_run(e, *_run(interpreter, args + [path], repo_root, pythonpath, extra))
                    if e["result"] == "pass":
                        passed.append((e, path))
                    elif e["failure_origin"] == "test":
                        supply.discard(component_id, c["id"], repo_root)
        _judge_all(crits, entries, judge, component_id, repo_root)
        scorer = _dep(repo_root, "gen/mutation-scorer", "mutation_scorer")
        result = scorer.score(component_id, repo_root, [p for _, p in passed], env)
        faulty = list(_get(result, "faulty_tests", []))
        for e, path in passed:
            if path in faulty:
                _fail(e, "test fails in the mutation sandbox", "test")
                supply.discard(component_id, e["id"], repo_root)
        return _get(result, "mutation_score"), _get(result, "mutation_error"), assets, drivers
    finally:
        _get(env, "close")()


def verify(component_id, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root).resolve()
    slug = component_id.removeprefix("comp-")
    comp_dir = repo_root / "specs" / "components" / slug
    front = _frontmatter(comp_dir / "component.md")
    sealed = front.get("sealed") == "true"
    code_dir = repo_root / front["source_path"] if sealed else repo_root / "gen" / slug
    crits = [_parse_criterion(p) for p in sorted((comp_dir / "acceptance").glob("*.md"))]
    entries = [{"id": c["id"], "covers": c["covers"], "kind": c["kind"], "result": None} for c in crits]
    with tempfile.TemporaryDirectory() as tmp:
        if sealed:
            _sealed(repo_root, slug, code_dir, crits, entries)
            _judge_all(crits, entries, judge, component_id, repo_root)
            score, error, assets, drivers = None, None, [], []
        else:
            score, error, assets, drivers = _unsealed(
                component_id, repo_root, slug, crits, entries, judge, test_author, tmp
            )
    drift = not code_dir.is_dir() or _drift(_load_code(code_dir, slug), _documented(comp_dir / "interface"))
    threshold = 0.9 if any(c["kind"] == "generated-test" and c["freeform"] for c in crits) else 0.8
    mutation_failed = error is not None or (score is not None and score < threshold)
    failed = any(e["result"] == "fail" and not c["advisory"] for c, e in zip(crits, entries))
    req_ids = sorted(p.stem for p in (comp_dir / "requirements").glob("R-*.md"))
    requirement_results = {
        r: "pass" if all(e["result"] == "pass" for e in entries if e["covers"] == r) else "fail"
        for r in req_ids
    }
    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=requirement_results,
        interface_drift=drift,
        mutation_score=score,
        mutation_error=error,
        assets=assets,
        drivers=drivers,
        overall="fail" if failed or drift or mutation_failed else "pass",
    )


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    opts = {"--repo-root": ".", "--format": "text"}
    positional = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        i += 1
        name, eq, value = tok.partition("=")
        if name in opts:
            if not eq:
                if i >= len(argv):
                    return _usage_error(f"{name} needs a value")
                value = argv[i]
                i += 1
            opts[name] = value
        elif tok.startswith("-") or positional:
            return _usage_error(f"unknown argument: {tok}")
        else:
            positional.append(tok)
    if not positional:
        return _usage_error("missing <component-id>")
    if opts["--format"] not in ("json", "text"):
        return _usage_error(f"invalid --format: {opts['--format']}")
    component_id = positional[0]
    repo_root = Path(opts["--repo-root"])
    if not (repo_root / "specs" / "components" / component_id.removeprefix("comp-") / "component.md").is_file():
        return _usage_error(f"unknown component: {component_id}")
    report = verify(component_id, repo_root)
    if opts["--format"] == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        lines = [f"{report.component_id}: {report.overall}"]
        lines += [f"  {c['id']}: {c['result']}" for c in report.criteria]
        print("\n".join(lines))
    return 0 if report.overall == "pass" else 1
