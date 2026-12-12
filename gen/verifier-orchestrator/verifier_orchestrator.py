"""Verifier orchestrator: runs every verification gate against one component.

Dispatches each acceptance criterion by its ``kind`` (``compiled``,
``generated-test``, ``llm-judge``), runs the interface drift check and the
mutation score, and produces one ``VerificationReport``.
"""
from __future__ import annotations

import ast
import dataclasses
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
from dataclasses import dataclass
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"

_TESTED_KINDS = ("compiled", "generated-test")
_CALL = re.compile(r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\(")


@dataclass
class VerificationReport:
    component_id: str
    criteria: list
    requirement_results: dict
    interface_drift: bool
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
        return dataclasses.asdict(self)


# ---------------------------------------------------------------- helpers


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    here = Path(__file__).absolute()
    return next(p for p in here.parents if p.name == "gen").parent


def _load_from(code_dir: Path, module_name: str, repo_root: Path):
    key = hashlib.sha256(str(Path(repo_root).absolute()).encode("utf-8")).hexdigest()[:16]
    load_name = f"_hotdocs_vo_{key}_{module_name}"
    package = Path(code_dir) / module_name / "__init__.py"
    if package.is_file():
        spec = importlib.util.spec_from_file_location(
            load_name, package, submodule_search_locations=[str(package.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(load_name, Path(code_dir) / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[load_name] = module
    spec.loader.exec_module(module)
    return module


def _load(repo_root: Path, rel_dir: str, module_name: str):
    code_dir = Path(repo_root) / rel_dir
    if not code_dir.is_dir():
        code_dir = _tool_root() / rel_dir
    return _load_from(code_dir, module_name, repo_root)


def _frontmatter(text: str) -> dict:
    fm = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        fm[key.strip()] = value.strip()
    return fm


def _read_criteria(acceptance_dir: Path) -> list:
    criteria = []
    for path in sorted(acceptance_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        covers = re.search(r"Covers:\s*`?([A-Za-z0-9-]+)", text)
        kind = re.search(r"^Kind:\s*`?([a-z-]+)", text[covers.end():], re.M)
        criteria.append({
            "id": re.search(r"^# (AC-[A-Za-z0-9-]+)", text, re.M).group(1),
            "covers": covers.group(1),
            "kind": kind.group(1) if kind else "compiled",
            "freeform": not re.search(r"^```gherkin[ \t]*$", text, re.M),
            "screenshot": bool(re.search(r"^Screenshots:", text, re.M)),
        })
    return criteria


# ---------------------------------------------------------------- drift


def _bare_blocks(text: str) -> list:
    blocks, current, in_block = [], None, False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_block:
                if current is not None:
                    blocks.append(current)
                in_block, current = False, None
            else:
                in_block = True
                current = [] if stripped == "```" else None
        elif current is not None:
            current.append(line)
    return blocks


def _param_names(rest: str) -> list:
    depth, piece, pieces = 1, "", []
    for ch in rest:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                break
        if ch == "," and depth == 1:
            pieces.append(piece)
            piece = ""
        else:
            piece += ch
    pieces.append(piece)
    names = []
    for p in pieces:
        m = re.match(r"\s*\**([A-Za-z_][A-Za-z0-9_]*)", p)
        if m:
            names.append(m.group(1))
    return names


def _documented(interface_dir: Path) -> list:
    found = []
    for name in ("library.md", "cli.md"):
        path = interface_dir / name
        if path.is_file():
            for block in _bare_blocks(path.read_text(encoding="utf-8")):
                for i, line in enumerate(block):
                    m = _CALL.match(line)
                    if m:
                        rest = "\n".join([line[m.end():]] + block[i + 1:])
                        found.append((m.group(1), _param_names(rest)))
    return found


def _drift(documented: list, code_dir: Path, module_name: str, repo_root: Path) -> bool:
    if not documented:
        return False
    try:
        module = _load_from(code_dir, module_name, repo_root)
        for name, params in documented:
            obj = module
            for part in name.split("."):
                obj = getattr(obj, part)
            if list(inspect.signature(obj).parameters) != params:
                return True
    except Exception:
        return True
    return False


# ---------------------------------------------------------------- runs


def _kill(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _descendants(pid: int) -> list:
    out = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in out.splitlines():
        child, parent = line.split()
        children.setdefault(int(parent), []).append(int(child))
    found, stack = [], [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found


def _marked_processes():
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-ww", "-U", str(os.getuid()), "-o", "pid=,command="],
            capture_output=True, text=True,
        ).stdout
        for line in out.splitlines():
            pid_text, _, command = line.strip().partition(" ")
            m = re.search(r"(?:^|\s)HOTDOCS_RUNS=(\S*)", command)
            if m:
                yield int(pid_text), m.group(1)
    else:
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
                if item.startswith(b"HOTDOCS_RUNS="):
                    yield int(entry.name), item[len(b"HOTDOCS_RUNS="):].decode("utf-8", "replace")


def _kill_marked(token: str, run_pid: int) -> None:
    skip = {run_pid, os.getpid()}
    for pid, runs in list(_marked_processes()):
        if pid not in skip and token in runs.split(":"):
            _kill(pid)


def _run_pytest(interpreter, targets, cwd: Path, pythonpath: list, args: list, extra_env: dict):
    token = secrets.token_hex(16)
    env = dict(os.environ)
    env.update(extra_env)
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)
    inherited = os.environ.get("HOTDOCS_RUNS")
    env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            [interpreter, "-m", "pytest", *args, *targets],
            cwd=str(cwd), env=env, stdout=log, stderr=subprocess.STDOUT,
        )
        timed_out = False
        try:
            proc.wait(timeout=DEFAULT_TEST_TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
            for pid in _descendants(proc.pid):
                _kill(pid)
            proc.kill()
            proc.wait()
        _kill_marked(token, proc.pid)
        log.seek(0)
        output = log.read().decode("utf-8", "replace")
    return proc.returncode, output, timed_out


# ---------------------------------------------------------------- results


def _detail(message) -> dict:
    return {"message": message, "expected": None, "actual": None}


def _fail(entry: dict, detail: dict, origin: str) -> None:
    entry["result"] = "fail"
    entry["failure_detail"] = detail
    entry["failure_origin"] = origin


def _compare(text: str):
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except SyntaxError:
        return None
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        if isinstance(node.ops[0], ast.Eq):
            return node.left, node.comparators[0], "equals"
        if isinstance(node.ops[0], ast.In):
            return node.comparators[0], node.left, "contains"
    return None


def _literal(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError):
        return None


def _failure_detail(output: str, timed_out: bool, returncode: int) -> dict:
    if timed_out:
        return _detail(f"timed out after {DEFAULT_TEST_TIMEOUT} seconds")
    lines = output.splitlines()
    errors = [line[1:].strip() for line in lines if line.startswith("E ")]
    sources = [line[1:].strip()[len("assert "):] for line in lines
               if line.startswith(">") and line[1:].strip().startswith("assert ")]
    message = next((e for e in errors if "DriverMisuse: " in e), None)
    if message is None and sources:
        described = _compare(sources[-1])
        if described:
            message = f"{ast.unparse(described[0])} {described[2]} {ast.unparse(described[1])} failed"
    if message is None:
        message = errors[0] if errors else f"pytest exited with code {returncode}"
    expected = actual = None
    for error in errors:
        text = error.removeprefix("AssertionError: ")
        if text.startswith("assert "):
            parsed = _compare(text[len("assert "):])
            if parsed:
                actual, expected = _literal(parsed[0]), _literal(parsed[1])
            break
    return {"message": message, "expected": expected, "actual": actual}


def _record(entry: dict, returncode: int, output: str, timed_out: bool) -> None:
    if returncode == 0:
        entry["result"] = "pass"
        return
    detail = _failure_detail(output, timed_out, returncode)
    origin = "test" if "DriverMisuse: " in str(detail["message"]) else "implementation"
    _fail(entry, detail, origin)


def _judge_all(criteria, entries, judge, component_id, repo_root) -> None:
    assembler = None
    for crit, entry in zip(criteria, entries):
        if crit["kind"] != "llm-judge":
            continue
        if judge is None:
            entry["result"] = "skipped"
            entry["rationale"] = None
            continue
        assembler = assembler or _load(repo_root, "gen/spec-bundle-assembler", "spec_bundle_assembler")
        bundle = assembler.assemble_criterion(component_id, crit["id"], repo_root)
        outcome = judge(bundle)
        raw = _get(outcome, "result")
        if raw is None:
            raw = _get(outcome, "verdict")
        if raw is None:
            raw = outcome
        entry["result"] = "pass" if raw is True or raw == "pass" else "fail"
        entry["rationale"] = _get(outcome, "rationale")


def _no_mutation() -> dict:
    return {"score": None, "error": None, "threshold": None,
            "mutants": None, "killed": None, "survivors": []}


def _report(component_id, criteria, entries, requirements, drift, mutation, assets, drivers):
    requirement_results = {}
    for rid in requirements:
        covering = [e["result"] for e in entries if e["covers"] == rid]
        requirement_results[rid] = "pass" if all(r == "pass" for r in covering) else "fail"
    failed = any(
        e["result"] == "fail" and (c["kind"] in _TESTED_KINDS or not c["screenshot"])
        for c, e in zip(criteria, entries)
    )
    score = mutation["score"]
    mutation_failed = mutation["error"] is not None or (
        score is not None and score < mutation["threshold"]
    )
    overall = "fail" if failed or drift or mutation_failed else "pass"
    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=requirement_results,
        interface_drift=drift,
        mutation_score=score,
        mutation_error=mutation["error"],
        mutation_threshold=mutation["threshold"],
        mutation_mutants=mutation["mutants"],
        mutation_killed=mutation["killed"],
        mutation_survivors=mutation["survivors"],
        assets=assets,
        drivers=drivers,
        overall=overall,
    )


# ---------------------------------------------------------------- verify


def _run_sealed(criteria, entries, root_abs: Path, slug: str, code_dir: Path) -> None:
    tests = []
    for path in sorted((root_abs / "verification" / slug).glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        tests += [(n.name, f"{path}::{n.name}") for n in tree.body
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for crit, entry in zip(criteria, entries):
        if crit["kind"] not in _TESTED_KINDS:
            continue
        prefix = "test_" + crit["id"].lower().replace("-", "_")
        targets = [node for name, node in tests if name == prefix or name.startswith(prefix + "_")]
        if not targets:
            _fail(entry, _detail("no characterization test"), "implementation")
            continue
        _record(entry, *_run_pytest(sys.executable, targets, root_abs, [str(code_dir)], [], {}))


def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    repo_root = Path(repo_root)
    root_abs = repo_root.absolute()
    slug = component_id.removeprefix("comp-")
    module_name = slug.replace("-", "_")
    spec_dir = repo_root / "specs" / "components" / slug
    fm = _frontmatter((spec_dir / "component.md").read_text(encoding="utf-8"))
    criteria = _read_criteria(spec_dir / "acceptance")
    requirements = sorted(p.stem for p in (spec_dir / "requirements").glob("R-*.md"))
    documented = _documented(spec_dir / "interface")
    entries = [{"id": c["id"], "covers": c["covers"], "kind": c["kind"], "result": None}
               for c in criteria]

    if fm.get("sealed") == "true":
        code_dir = root_abs / fm.get("source_path", "")
        _run_sealed(criteria, entries, root_abs, slug, code_dir)
        _judge_all(criteria, entries, judge, component_id, repo_root)
        drift = not code_dir.is_dir() or _drift(documented, code_dir, module_name, repo_root)
        return _report(component_id, criteria, entries, requirements, drift,
                       _no_mutation(), [], [])

    code_dir = root_abs / "gen" / slug
    env = _load(repo_root, "gen/run-environment", "run_environment").prepare(component_id, repo_root)
    try:
        tested = [(c, e) for c, e in zip(criteria, entries) if c["kind"] in _TESTED_KINDS]
        mutation = _no_mutation()
        if not _get(env, "ok"):
            for _crit, entry in tested:
                _fail(entry, _detail(_get(env, "failure_message")), "environment")
            _judge_all(criteria, entries, judge, component_id, repo_root)
        else:
            interpreter = _get(env, "interpreter")
            pythonpath = [str(code_dir), str(_get(env, "plugin_dir"))]
            args = env.pytest_args()
            run_env = env.env_for(code_dir)
            asset_paths = [_get(a, "path") for a in _get(env, "assets")[1:]]
            paths = {}
            with tempfile.TemporaryDirectory() as tmp:
                compiled = {}
                if any(c["kind"] == "compiled" for c, _e in tested):
                    compiler = _load(repo_root, "pipeline/criterion-compiler", "criterion_compiler")
                    report = compiler.compile(component_id, repo_root, "pytest", Path(tmp))
                    compiled = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
                supplier = None
                for crit, entry in tested:
                    if crit["kind"] == "compiled":
                        out = compiled.get(crit["id"])
                        if _get(out, "status") != "compiled":
                            _fail(entry, _detail(_get(out, "message")), "implementation")
                            continue
                        test_file = str(root_abs / _get(out, "file"))
                        _record(entry, *_run_pytest(interpreter, [test_file], root_abs,
                                                    pythonpath, args, run_env))
                        continue
                    supplier = supplier or _load(repo_root, "gen/test-supply", "test_supply")
                    supplied = supplier.supply(
                        component_id, crit["id"], repo_root, test_author=test_author,
                        interpreter=interpreter, assets=asset_paths,
                        drivers=env.driver_fixtures(),
                    )
                    authoring = _get(supplied, "test_authoring")
                    if authoring is not None:
                        entry["test_authoring"] = authoring
                    if _get(supplied, "failure_origin") == "test":
                        _fail(entry, _detail(_get(supplied, "failure_message")), "test")
                        continue
                    test_file = str(root_abs / _get(supplied, "path"))
                    paths[crit["id"]] = test_file
                    _record(entry, *_run_pytest(interpreter, [test_file], root_abs,
                                                pythonpath, args, run_env))
                    if entry.get("failure_origin") == "test":
                        supplier.discard(component_id, crit["id"], repo_root)

                _judge_all(criteria, entries, judge, component_id, repo_root)

                generated = [(c, e) for c, e in tested if c["kind"] == "generated-test"]
                tests = [paths[c["id"]] for c, e in generated if e["result"] == "pass"]
                scorer = _load(repo_root, "gen/mutation-scorer", "mutation_scorer")
                result = scorer.score(component_id, repo_root, tests, env)
                faulty = list(_get(result, "faulty_tests"))
                for crit, entry in generated:
                    if paths.get(crit["id"]) in faulty:
                        _fail(entry, _detail("test fails in the mutation sandbox"), "test")
                        supplier.discard(component_id, crit["id"], repo_root)
                score = _get(result, "mutation_score")
                mutation["score"] = score
                mutation["error"] = _get(result, "mutation_error")
                mutation["survivors"] = list(_get(result, "survivors"))
                if score is not None:
                    freeform = any(c["freeform"] for c, _e in generated)
                    mutation["threshold"] = 0.9 if freeform else 0.8
                    mutation["mutants"] = _get(result, "mutants")
                    mutation["killed"] = _get(result, "killed")
        drift = _drift(documented, code_dir, module_name, repo_root)
        return _report(component_id, criteria, entries, requirements, drift, mutation,
                       list(_get(env, "assets")), list(_get(env, "drivers")))
    finally:
        env.close()


# ---------------------------------------------------------------- CLI


def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    component_id = None
    repo_root = "."
    fmt = "text"
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in ("--repo-root", "--format"):
            if not eq:
                if i + 1 >= len(argv):
                    return _usage(f"{name} needs a value")
                i += 1
                value = argv[i]
            if name == "--repo-root":
                repo_root = value
            else:
                fmt = value
        elif token.startswith("-") or component_id is not None:
            return _usage(f"unknown argument: {token}")
        else:
            component_id = token
        i += 1
    if component_id is None:
        return _usage("missing <component-id>")
    if fmt not in ("json", "text"):
        return _usage(f"invalid --format: {fmt}")
    root = Path(repo_root)
    slug = component_id.removeprefix("comp-")
    if not (root / "specs" / "components" / slug / "component.md").is_file():
        return _usage(f"unknown component: {component_id}")
    report = verify(component_id, root)
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{component_id}: {report.overall}")
        for entry in report.criteria:
            print(f"  {entry['id']}: {entry['result']}")
    return 0 if report.overall == "pass" else 1
