"""Verifier orchestrator: runs every verification gate against one component."""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import importlib.util
import inspect
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@4.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

_USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"
_RUN_KINDS = ("compiled", "generated-test")

_ID_RE = re.compile(r"^#\s+(AC-[A-Za-z0-9-]+)", re.M)
_COVERS_RE = re.compile(r"Covers:[\s*`]*([RP]-[A-Za-z0-9-]*[A-Za-z0-9])")
_KIND_RE = re.compile(r"^Kind:\s*`?([a-z-]+)", re.M)
_DOC_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\(")
_PARAM_RE = re.compile(r"\s*\*{0,2}([A-Za-z_][A-Za-z0-9_]*)")
_DEF_RE = re.compile(r"^(?:async\s+)?def\s+(\w+)\s*\(", re.M)
_E_LINE_RE = re.compile(r"E\s+(\S.*)")

_COMPARE_FILE = "hotdocs_compare.json"
_CONFTEST = '''import json
from pathlib import Path

_OUT = Path(__file__).with_name("hotdocs_compare.json")


def pytest_assertrepr_compare(config, op, left, right):
    if not _OUT.exists():
        _OUT.write_text(json.dumps({"op": op, "left": repr(left), "right": repr(right)}))
'''


@dataclasses.dataclass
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
        return {f.name: getattr(self, f.name) for f in dataclasses.fields(self)}


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    return next(p.parent for p in Path(__file__).absolute().parents if p.name == "gen")


def _load_module(code_dir, module_name):
    code_dir = Path(code_dir)
    digest = hashlib.sha256(str(code_dir).encode("utf-8")).hexdigest()[:16]
    load_name = f"_hotdocs_vo_{digest}_{module_name}"
    flat = code_dir / f"{module_name}.py"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location(load_name, flat)
    else:
        package = code_dir / module_name
        spec = importlib.util.spec_from_file_location(
            load_name, package / "__init__.py", submodule_search_locations=[str(package)]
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


def _load_dependency(repo_root, rel_dir, module_name):
    base = Path(repo_root) / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    return _load_module(base, module_name)


def _frontmatter(text):
    fields = {}
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


def _parse_criteria(acceptance_dir):
    criteria = []
    for path in sorted(Path(acceptance_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        covers = _COVERS_RE.search(text)
        kind = _KIND_RE.search(text, covers.end())
        lines = text.splitlines()
        criteria.append({
            "id": _ID_RE.search(text).group(1),
            "covers": covers.group(1),
            "kind": kind.group(1),
            "freeform": not any(line.rstrip() == "```gherkin" for line in lines),
            "screenshot": any(line.startswith("Screenshots:") for line in lines),
        })
    return criteria


def _params(rest):
    parts = []
    current = ""
    depth = 0
    for ch in rest:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    names = []
    for part in parts:
        match = _PARAM_RE.match(part)
        if match:
            names.append(match.group(1))
    return names


def _documented(text):
    documented = []
    lines = text.splitlines()
    fence = None
    for index, line in enumerate(lines):
        if line.startswith("```"):
            fence = (line.rstrip() == "```") if fence is None else None
            continue
        if fence:
            match = _DOC_RE.match(line)
            if match:
                rest = "\n".join(lines[index:])[match.end():]
                documented.append((match.group(0)[:-1], _params(rest)))
    return documented


def _interface_drift(interface_dir, code_dir, module_name):
    documented = []
    for name in ("library.md", "cli.md"):
        path = Path(interface_dir) / name
        if path.is_file():
            documented += _documented(path.read_text(encoding="utf-8"))
    try:
        module = _load_module(code_dir, module_name)
    except Exception:
        return True
    for name, params in documented:
        obj = module
        for part in name.split("."):
            if not hasattr(obj, part):
                return True
            obj = getattr(obj, part)
        try:
            actual = list(inspect.signature(obj).parameters)
        except (TypeError, ValueError):
            return True
        if actual != params:
            return True
    return False


def _kill_tree(proc):
    listing = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in listing.splitlines():
        pid, ppid = (int(field) for field in line.split())
        children.setdefault(ppid, []).append(pid)
    descendants = []
    stack = [proc.pid]
    while stack:
        for child in children.get(stack.pop(), []):
            descendants.append(child)
            stack.append(child)
    for pid in descendants:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    proc.kill()


def _failure_message(output, returncode):
    for line in output.splitlines():
        match = _E_LINE_RE.match(line)
        if match:
            return match.group(1).strip()
    return f"pytest exited with code {returncode}"


def _run_pytest(interpreter, args, cwd, env):
    timeout = DEFAULT_TEST_TIMEOUT
    proc = subprocess.Popen(
        [str(interpreter), "-m", "pytest", *args],
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        proc.communicate()
        return False, f"test timed out after {timeout} seconds"
    if proc.returncode == 0:
        return True, None
    return False, _failure_message(output, proc.returncode)


def _run_env(pythonpath, extra):
    env = dict(os.environ)
    env.update(extra)
    env["PYTHONPATH"] = os.pathsep.join(pythonpath)
    return env


def _set_fail(entry, message, origin, expected=None, actual=None):
    entry["result"] = "fail"
    entry["failure_detail"] = {"message": message, "expected": expected, "actual": actual}
    entry["failure_origin"] = origin


def _literal(text):
    try:
        return ast.literal_eval(text)
    except Exception:
        return None


def _run_sealed(entries, repo_root, slug, code_dir):
    files = sorted((repo_root / "verification" / slug).glob("test_*.py"))
    tests = [(f, name) for f in files for name in _DEF_RE.findall(f.read_text(encoding="utf-8"))]
    env = _run_env([str(code_dir)], {})
    for entry in entries:
        if entry["kind"] in _RUN_KINDS:
            base = "test_" + entry["id"].lower().replace("-", "_")
            node_ids = [f"{f}::{n}" for f, n in tests if n == base or n.startswith(base + "_")]
            if not node_ids:
                _set_fail(entry, "no characterization test", "implementation")
                continue
            ok, message = _run_pytest(sys.executable, ["-p", "no:cacheprovider", *node_ids], repo_root, env)
            if ok:
                entry["result"] = "pass"
            else:
                _set_fail(entry, message, "implementation")


def _run_unsealed(component_id, repo_root, code_dir, entries, environment, test_author):
    interpreter = _get(environment, "interpreter")
    plugin_dir = _get(environment, "plugin_dir")
    pytest_args = list(_get(environment, "pytest_args")()) + ["-p", "no:cacheprovider"]
    env = _run_env([str(code_dir), str(plugin_dir)], _get(environment, "env_for")(code_dir))
    asset_paths = [_get(asset, "path") for asset in list(_get(environment, "assets"))[1:]]
    driver_fixtures = list(_get(environment, "driver_fixtures")())
    test_supply = _load_dependency(repo_root, "gen/test-supply", "test_supply")
    passed = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        outputs = {}
        if any(entry["kind"] == "compiled" for entry in entries):
            compiler = _load_dependency(repo_root, "pipeline/criterion-compiler", "criterion_compiler")
            report = compiler.compile(component_id, repo_root, out_dir=tmp_dir)
            outputs = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
            (tmp_dir / "conftest.py").write_text(_CONFTEST, encoding="utf-8")
        compare = tmp_dir / _COMPARE_FILE
        for entry in entries:
            if entry["kind"] == "compiled":
                output = outputs.get(entry["id"])
                if _get(output, "status") != "compiled":
                    _set_fail(entry, _get(output, "message"), "implementation")
                    continue
                compare.unlink(missing_ok=True)
                test_file = repo_root / _get(output, "file")
                ok, message = _run_pytest(interpreter, [*pytest_args, str(test_file)], repo_root, env)
                if ok:
                    entry["result"] = "pass"
                    continue
                expected = actual = None
                if compare.is_file():
                    data = json.loads(compare.read_text(encoding="utf-8"))
                    left, right = _literal(data["left"]), _literal(data["right"])
                    expected, actual = (left, right) if data["op"] == "in" else (right, left)
                _set_fail(entry, message, "implementation", expected, actual)
            elif entry["kind"] == "generated-test":
                supplied = test_supply.supply(
                    component_id, entry["id"], repo_root,
                    test_author=test_author, interpreter=interpreter,
                    assets=asset_paths, drivers=driver_fixtures,
                )
                authoring = _get(supplied, "test_authoring")
                if authoring is not None:
                    entry["test_authoring"] = authoring
                if _get(supplied, "failure_origin") == "test":
                    _set_fail(entry, _get(supplied, "failure_message"), "test")
                    continue
                path = str(_get(supplied, "path"))
                ok, message = _run_pytest(interpreter, [*pytest_args, path], repo_root, env)
                if ok:
                    entry["result"] = "pass"
                    passed.append((entry, path))
                else:
                    _set_fail(entry, message, "implementation")
    scorer = _load_dependency(repo_root, "gen/mutation-scorer", "mutation_scorer")
    result = scorer.score(component_id, repo_root, [path for _, path in passed], environment)
    faulty = list(_get(result, "faulty_tests"))
    for entry, path in passed:
        if path in faulty:
            _set_fail(entry, "test fails in the mutation sandbox", "test")
            test_supply.discard(component_id, entry["id"], repo_root)
    return _get(result, "mutation_score"), _get(result, "mutation_error")


def _judge_all(component_id, repo_root, entries, judge):
    for entry in entries:
        if entry["kind"] in _RUN_KINDS:
            continue
        if judge is None:
            entry["result"] = "skipped"
            entry["rationale"] = None
            continue
        assembler = _load_dependency(repo_root, "gen/spec-bundle-assembler", "spec_bundle_assembler")
        bundle = assembler.assemble_criterion(component_id, entry["id"], repo_root)
        outcome = judge(bundle)
        if isinstance(outcome, Mapping):
            value = outcome.get("result", outcome.get("verdict"))
            rationale = outcome.get("rationale")
        else:
            value, rationale = outcome, None
        entry["result"] = "pass" if value is True or value == "pass" else "fail"
        entry["rationale"] = rationale


def verify(component_id, repo_root, judge=None, test_author=None):
    repo_root = Path(repo_root).resolve()
    slug = component_id.removeprefix("comp-")
    module_name = slug.replace("-", "_")
    comp_dir = repo_root / "specs" / "components" / slug
    fields = _frontmatter((comp_dir / "component.md").read_text(encoding="utf-8"))
    criteria = _parse_criteria(comp_dir / "acceptance")
    entries = [
        {"id": c["id"], "covers": c["covers"], "kind": c["kind"], "result": None}
        for c in criteria
    ]
    mutation_score = None
    mutation_error = None
    mutation_failed = False
    if fields.get("sealed") == "true":
        code_dir = repo_root / fields["source_path"].strip("\"'")
        _run_sealed(entries, repo_root, slug, code_dir)
        assets = []
        drivers = []
    else:
        code_dir = repo_root / "gen" / slug
        run_environment = _load_dependency(repo_root, "gen/run-environment", "run_environment")
        environment = run_environment.prepare(component_id, repo_root)
        try:
            assets = list(_get(environment, "assets"))
            drivers = list(_get(environment, "drivers"))
            if _get(environment, "ok"):
                mutation_score, mutation_error = _run_unsealed(
                    component_id, repo_root, code_dir, entries, environment, test_author
                )
                threshold = 0.9 if any(
                    c["kind"] == "generated-test" and c["freeform"] for c in criteria
                ) else 0.8
                mutation_failed = mutation_error is not None or (
                    mutation_score is not None and mutation_score < threshold
                )
            else:
                for entry in entries:
                    if entry["kind"] in _RUN_KINDS:
                        _set_fail(entry, _get(environment, "failure_message"), "environment")
        finally:
            _get(environment, "close")()
    _judge_all(component_id, repo_root, entries, judge)
    drift = _interface_drift(comp_dir / "interface", code_dir, module_name)
    failed = drift or mutation_failed or any(
        e["result"] == "fail" and (e["kind"] in _RUN_KINDS or not c["screenshot"])
        for c, e in zip(criteria, entries)
    )
    rids = sorted(p.stem for p in (comp_dir / "requirements").glob("R-*.md"))
    requirement_results = {
        rid: "fail" if any(e["covers"] == rid and e["result"] != "pass" for e in entries) else "pass"
        for rid in rids
    }
    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=requirement_results,
        interface_drift=drift,
        mutation_score=mutation_score,
        mutation_error=mutation_error,
        assets=assets,
        drivers=drivers,
        overall="fail" if failed else "pass",
    )


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    values = {"--repo-root": ".", "--format": "text"}
    component_id = None
    index = 0
    while index < len(argv):
        token = argv[index]
        name, sep, value = token.partition("=")
        if sep and name in values:
            values[name] = value
        elif token in values:
            if index + 1 == len(argv):
                return _usage_error(f"{token} needs a value")
            index += 1
            values[token] = argv[index]
        elif token.startswith("-") or component_id is not None:
            return _usage_error(f"unknown argument: {token}")
        else:
            component_id = token
        index += 1
    if component_id is None:
        return _usage_error("missing <component-id>")
    if values["--format"] not in ("json", "text"):
        return _usage_error(f"invalid --format: {values['--format']}")
    repo_root = Path(values["--repo-root"])
    slug = component_id.removeprefix("comp-")
    if not (repo_root / "specs" / "components" / slug / "component.md").is_file():
        return _usage_error(f"unknown component: {component_id}")
    report = verify(component_id, repo_root)
    if values["--format"] == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{report.component_id}: {report.overall}")
        for criterion in report.criteria:
            print(f"  {criterion['id']}: {criterion['result']}")
    return 0 if report.overall == "pass" else 1
