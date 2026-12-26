"""Verifier orchestrator: runs every verification gate against one component.

`verify` dispatches each acceptance criterion by its `kind`, runs each test,
checks interface drift, scores mutation strength and returns one
`VerificationReport`.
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
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

USAGE = (
    "usage: hotdocs verify-component <component-id> "
    "[--repo-root=<dir>] [--format=json|text]"
)

REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal "
    "such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold the "
    "call only as text it never runs"
)

_PYTEST_EXTRA = ["-p", "no:cacheprovider", "-vv"]

_AC_RE = re.compile(r"^#[ \t]+(AC-[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?)(?![A-Za-z0-9_-])", re.M)
_COVERS_RE = re.compile(
    r"Covers:\**[ \t]*`?(?:@covers:)?([RP]-[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?)"
)
_KIND_RE = re.compile(r"^\**Kind:\**[ \t]*`?(compiled|generated-test|llm-judge)\b", re.M)
_SHOT_RE = re.compile(r"^Screenshots:", re.M)
_R_RE = re.compile(r"^(?:#[ \t]+|\*\*)(R-[A-Z0-9]+(?:-[A-Z0-9]+)*[a-z]?)", re.M)
_DOC_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\(")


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
    containment: str | None
    overall: str

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


# --------------------------------------------------------------------------
# Generic helpers


def _get(obj, name, default=None):
    """Dual dict-or-attribute access for any value read from a dependency."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root() -> Path:
    here = Path(os.path.abspath(__file__))
    return next(p for p in here.parents if p.name == "gen").parent


def _module_path(directory: Path, module: str) -> Path:
    pkg = directory / module / "__init__.py"
    return pkg if pkg.is_file() else directory / f"{module}.py"


def _load_from_dir(directory: Path, module: str):
    """Load `module` from `directory` by path, registered under a name unique
    to that path (so to its repo_root) before it executes."""
    path = _module_path(directory, module)
    name = (
        "_hotdocs_vo_"
        + hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]
        + "_"
        + module
    )
    locations = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=locations
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = saved
    return mod


class _Loader:
    """Loads each dependency once per `verify`, keyed by (repo_root, module)."""

    def __init__(self, root: Path):
        self.root = root
        self.cache = {}

    def _load(self, sub: str, slug: str, module: str):
        key = (str(self.root), module)
        if key not in self.cache:
            directory = self.root / sub / slug
            directory = directory if directory.is_dir() else _tool_root() / sub / slug
            self.cache[key] = _load_from_dir(directory, module)
        return self.cache[key]

    def get(self, slug: str, module: str):
        return self._load("gen", slug, module)

    def compiler(self):
        return self._load("pipeline", "criterion-compiler", "criterion_compiler")


def _rel(path: Path, root_abs: Path) -> str:
    return Path(os.path.relpath(path, root_abs)).as_posix()


# --------------------------------------------------------------------------
# Corpus reading


def _frontmatter(text: str) -> dict:
    lines = text.splitlines()
    fm = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                fm[key.strip()] = value.strip()
    return fm


def _gherkin(text: str):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "```gherkin":
            body = []
            for inner in lines[i + 1:]:
                if inner.strip().startswith("```"):
                    break
                body.append(inner)
            return "\n".join(body)
    return None


def _read_criteria(acc_dir: Path) -> list:
    criteria = []
    for path in sorted(acc_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        covers = _COVERS_RE.search(text)
        kind = _KIND_RE.search(text, covers.end() if covers else 0)
        criteria.append({
            "id": _AC_RE.search(text).group(1),
            "covers": covers.group(1) if covers else None,
            "kind": kind.group(1) if kind else "compiled",
            "file": path,
            "freeform": _gherkin(text) is None,
            "screenshots": bool(_SHOT_RE.search(text)),
        })
    return criteria


def _requirement_ids(req_dir: Path) -> list:
    ids = []
    for path in sorted(req_dir.glob("*.md")):
        m = _R_RE.search(path.read_text(encoding="utf-8"))
        if m and m.group(1) not in ids:
            ids.append(m.group(1))
    return sorted(ids)


# --------------------------------------------------------------------------
# Interface drift


def _split_params(text: str) -> list:
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    names = []
    for part in parts:
        name = re.split(r"[:=]", part, maxsplit=1)[0].strip().lstrip("*").strip()
        if name and name != "/":
            names.append(name)
    return names


def _params(lines: list, i: int, col: int):
    depth, buf, j, pos = 1, [], i, col
    while j < len(lines):
        line = lines[j]
        if j > i and line.lstrip().startswith("```"):
            break
        while pos < len(line):
            ch = line[pos]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
                if depth == 0:
                    return _split_params("".join(buf)), j + 1
            buf.append(ch)
            pos += 1
        buf.append(" ")
        j += 1
        pos = 0
    return _split_params("".join(buf)), j


def _documented(text: str) -> list:
    out = []
    lines = text.splitlines()
    in_block = bare = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            bare = (not in_block) and line.strip() == "```"
            in_block = not in_block
            i += 1
            continue
        m = _DOC_RE.match(line) if in_block and bare else None
        if m:
            params, i = _params(lines, i, m.end())
            out.append((m.group(1), params))
            continue
        i += 1
    return out


def _drift_findings(root_abs: Path, iface_dir: Path, code_dir: Path, module: str) -> list:
    rel = _rel(_module_path(code_dir, module), root_abs)
    try:
        mod = _load_from_dir(code_dir, module)
    except Exception as exc:
        return [f"{rel} could not be loaded: {type(exc).__name__}"]
    findings = []
    for doc in ("library.md", "cli.md"):
        path = iface_dir / doc
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        for name, params in _documented(text):
            shown = f"{name}({', '.join(params)}) is documented, but "
            obj = mod
            try:
                for part in name.split("."):
                    obj = getattr(obj, part)
            except AttributeError:
                finding = shown + f"{rel} does not define it"
            else:
                try:
                    generated = [p.name for p in inspect.signature(obj).parameters.values()]
                except Exception:
                    finding = shown + f"{name} in {rel} has no readable signature"
                else:
                    finding = (
                        None if generated == params
                        else shown + f"{rel} defines {name}({', '.join(generated)})"
                    )
            if finding and finding not in findings:
                findings.append(finding)
    return findings


# --------------------------------------------------------------------------
# Running tests


def _run(cmd: list, env: dict, cwd: Path, rt):
    """Run one test command with the timeout, tree kill and run mark."""
    timeout = DEFAULT_TEST_TIMEOUT
    token = secrets.token_hex(16)
    inherited = os.environ.get("HOTDOCS_RUNS")
    run_env = dict(env, HOTDOCS_RUNS=f"{inherited}:{token}" if inherited else token)
    timed_out = False
    with tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(
            [str(part) for part in cmd], cwd=str(cwd), env=run_env,
            stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        )
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            rt.kill_tree(proc.pid)
            proc.wait()
            timed_out = True
        rt.end_marked(token, proc.pid)
        out.seek(0)
        text = out.read().decode("utf-8", "replace")
    return proc.returncode, timed_out, timeout, text


def _split_compare(expr: str):
    """(expected, actual) of `actual == expected` or `expected in actual`."""
    for op, contains in ((" == ", False), (" in ", True)):
        start = 0
        while (i := expr.find(op, start)) != -1:
            start = i + 1
            try:
                left = ast.literal_eval(expr[:i])
                right = ast.literal_eval(expr[i + len(op):])
            except Exception:
                continue
            return (left, right) if contains else (right, left)
    return None, None


def _compared(elines: list):
    for line in elines:
        text = line.removeprefix("AssertionError: ")
        if text.startswith("assert "):
            return _split_compare(text[len("assert "):])
    return None, None


def _entry(c: dict) -> dict:
    return {"id": c["id"], "covers": c["covers"], "kind": c["kind"], "result": None}


def _fail(entry: dict, origin: str, message, expected=None, actual=None) -> dict:
    entry["result"] = "fail"
    entry["failure_detail"] = {"message": message, "expected": expected, "actual": actual}
    entry["failure_origin"] = origin
    return entry


def _outcome(entry: dict, rc, timed_out: bool, timeout, output: str) -> dict:
    if timed_out:
        return _fail(entry, "implementation", f"test run timed out after {timeout} seconds")
    if rc == 0:
        entry["result"] = "pass"
        return entry
    elines = [line[1:].strip() for line in output.splitlines() if line.startswith("E ")]
    message = (
        elines[0].removeprefix("AssertionError: ") if elines
        else "\n".join(output.strip().splitlines()[-1:])
    )
    expected, actual = _compared(elines)
    origin = "test" if "DriverMisuse: " in output else "implementation"
    return _fail(entry, origin, message, expected, actual)


def _exc_message(slug: str, c: dict, exc: Exception) -> str:
    return (
        f"specs/components/{slug}/acceptance/{c['file'].name}: "
        f"{type(exc).__name__}: {exc}"
    )


def _characterization_tests(directory: Path) -> list:
    found = []
    for path in sorted(directory.glob("test_*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        found += [
            (f"{path}::{node.name}", node.name)
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
    return found


# --------------------------------------------------------------------------
# Judging


def _judged(c: dict, judge, loader: _Loader, component_id: str, root: Path) -> dict:
    entry = {"id": c["id"], "covers": c["covers"], "kind": c["kind"],
             "result": "skipped", "rationale": None}
    if judge is None:
        return entry
    sba = loader.get("spec-bundle-assembler", "spec_bundle_assembler")
    bundle = sba.assemble_criterion(component_id, c["id"], root)
    outcome = judge(bundle)
    verdict = next(
        (v for v in (_get(outcome, "result"), _get(outcome, "verdict")) if v is not None),
        outcome,
    )
    entry["result"] = "pass" if verdict in (True, "pass") else "fail"
    entry["rationale"] = _get(outcome, "rationale")
    return entry


def _judge_all(criteria, entries, judge, loader, component_id, root) -> None:
    for i, c in enumerate(criteria):
        if c["kind"] == "llm-judge":
            entries[i] = _judged(c, judge, loader, component_id, root)


# --------------------------------------------------------------------------
# Verdict and report


def _any_failed(criteria: list, entries: list) -> bool:
    return any(
        e["result"] == "fail" and (c["kind"] != "llm-judge" or not c["screenshots"])
        for c, e in zip(criteria, entries)
    )


def _requirement_results(declared: list, entries: list) -> dict:
    out = {}
    for rid in declared:
        results = [e["result"] for e in entries if e["covers"] == rid]
        out[rid] = "pass" if all(r == "pass" for r in results) else "fail"
    return out


# --------------------------------------------------------------------------
# verify


def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    root = Path(repo_root)
    root_abs = Path(os.path.abspath(root))
    slug = component_id.removeprefix("comp-")
    module = slug.replace("-", "_")
    comp_dir = root_abs / "specs" / "components" / slug
    fm = _frontmatter((comp_dir / "component.md").read_text(encoding="utf-8"))
    criteria = _read_criteria(comp_dir / "acceptance")
    declared = _requirement_ids(comp_dir / "requirements")
    loader = _Loader(root)
    if fm.get("sealed") == "true":
        return _verify_sealed(component_id, root, root_abs, slug, module, comp_dir,
                              fm["source_path"], criteria, declared, judge, loader)
    return _verify_unsealed(component_id, root, root_abs, slug, module, comp_dir,
                            criteria, declared, judge, test_author, loader)


def _verify_sealed(component_id, root, root_abs, slug, module, comp_dir,
                   source_path, criteria, declared, judge, loader) -> VerificationReport:
    src = root_abs / source_path
    drift = (
        _drift_findings(root_abs, comp_dir / "interface", src, module)
        if src.is_dir() else [f"{source_path} does not exist"]
    )
    tests = _characterization_tests(root_abs / "verification" / slug)
    run_env = dict(os.environ, PYTHONPATH=str(src), PYTHONDONTWRITEBYTECODE="1")
    entries = [None] * len(criteria)
    for i, c in enumerate(criteria):
        if c["kind"] == "llm-judge":
            continue
        entry = _entry(c)
        try:
            base = "test_" + c["id"].lower().replace("-", "_")
            nodes = [node for node, name in tests if name == base or name.startswith(base + "_")]
            if nodes:
                rt = loader.get("run-environment", "run_environment")
                rc, timed_out, timeout, output = _run(
                    [sys.executable, "-m", "pytest", *nodes, *_PYTEST_EXTRA],
                    run_env, root_abs, rt,
                )
                _outcome(entry, rc, timed_out, timeout, output)
            else:
                _fail(entry, "implementation", "no characterization test")
        except Exception as exc:
            _fail(entry, "environment", _exc_message(slug, c, exc))
        entries[i] = entry
    _judge_all(criteria, entries, judge, loader, component_id, root)
    failed = _any_failed(criteria, entries) or bool(drift)
    return VerificationReport(
        component_id=component_id,
        criteria=entries,
        requirement_results=_requirement_results(declared, entries),
        interface_drift=bool(drift),
        interface_drift_findings=drift,
        mutation_score=None,
        mutation_error=None,
        mutation_threshold=None,
        mutation_mutants=None,
        mutation_killed=None,
        mutation_survivors=[],
        assets=[],
        drivers=[],
        containment=None,
        overall="fail" if failed else "pass",
    )


def _verify_unsealed(component_id, root, root_abs, slug, module, comp_dir,
                     criteria, declared, judge, test_author, loader) -> VerificationReport:
    rt = loader.get("run-environment", "run_environment")
    env = rt.prepare(component_id, root)
    code_dir = root_abs / "gen" / slug
    try:
        runnable = [i for i, c in enumerate(criteria) if c["kind"] != "llm-judge"]
        cont = rt.containment() if runnable else None
        note = None if cont is None else _get(cont, "note")
        ok = bool(_get(env, "ok"))
        entries = [None] * len(criteria)
        tests = {}

        with tempfile.TemporaryDirectory() as tmp:
            if ok:
                interpreter = _get(env, "interpreter")
                pytest_args = list(_get(env, "pytest_args")())
                asset_paths = [_get(a, "path") for a in list(_get(env, "assets"))[1:]]
                driver_fixtures = list(_get(env, "driver_fixtures")())
                run_env = dict(os.environ)
                run_env.update(_get(env, "env_for")(code_dir))
                run_env["PYTHONPATH"] = os.pathsep.join(
                    [str(code_dir), str(_get(env, "plugin_dir"))]
                )
                run_env["HOTDOCS_CONTAINED"] = "1"
                run_env["PYTHONDONTWRITEBYTECODE"] = "1"

                compile_error = None
                outputs = {}
                if any(criteria[i]["kind"] == "compiled" for i in runnable):
                    try:
                        report = loader.compiler().compile(component_id, root, out_dir=Path(tmp))
                        outputs = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
                    except Exception as exc:
                        compile_error = exc

                def handle(c):
                    entry = _entry(c)
                    generated = c["kind"] == "generated-test"
                    try:
                        if generated:
                            supplied = loader.get("test-supply", "test_supply").supply(
                                component_id, c["id"], root, test_author=test_author,
                                interpreter=interpreter, assets=asset_paths,
                                drivers=driver_fixtures,
                            )
                            if _get(supplied, "authored"):
                                entry["test_authoring"] = _get(supplied, "test_authoring")
                            if _get(supplied, "failure_origin") == "test":
                                return _fail(entry, "test", _get(supplied, "failure_message")), None
                            test_path = root_abs / _get(supplied, "path")
                        else:
                            if compile_error is not None:
                                raise compile_error
                            out = outputs[c["id"]]
                            if _get(out, "status") != "compiled":
                                return _fail(entry, "implementation", _get(out, "message")), None
                            test_path = root_abs / _get(out, "file")
                        if not _get(cont, "contained"):
                            code_files = sorted(p.resolve() for p in code_dir.rglob("*.py"))
                            findings = rt.unsafe_signals(code_files + [test_path.resolve()])
                            if findings:
                                return _fail(entry, "environment", REFUSAL.format(findings[0])), None
                        rc, timed_out, timeout, output = _run(
                            list(_get(cont, "prefix")())
                            + [interpreter, "-m", "pytest", str(test_path),
                               *pytest_args, *_PYTEST_EXTRA],
                            run_env, root_abs, rt,
                        )
                        _outcome(entry, rc, timed_out, timeout, output)
                        if generated and entry.get("failure_origin") == "test":
                            loader.get("test-supply", "test_supply").discard(
                                component_id, c["id"], root
                            )
                        passed = generated and entry["result"] == "pass"
                        return entry, (str(test_path) if passed else None)
                    except Exception as exc:
                        return _fail(entry, "environment", _exc_message(slug, c, exc)), None

                for i in runnable:
                    entries[i], path = handle(criteria[i])
                    if path is not None:
                        tests[path] = i
            else:
                for i in runnable:
                    entries[i] = _fail(_entry(criteria[i]), "environment",
                                       _get(env, "failure_message"))

            _judge_all(criteria, entries, judge, loader, component_id, root)

        score = error = threshold = mutants = killed = None
        survivors = []
        if ok:
            mres = loader.get("mutation-scorer", "mutation_scorer").score(
                component_id, root, list(tests), env
            )
            faulty_output = _get(mres, "faulty_output")
            for path in _get(mres, "faulty_tests"):
                i = tests[path]
                c = criteria[i]
                try:
                    _fail(entries[i], "test",
                          "test fails in the mutation sandbox: " + str(faulty_output[path]))
                    loader.get("test-supply", "test_supply").discard(component_id, c["id"], root)
                except Exception as exc:
                    _fail(entries[i], "environment", _exc_message(slug, c, exc))
            score = _get(mres, "mutation_score")
            error = _get(mres, "mutation_error")
            survivors = list(_get(mres, "survivors"))
            if score is not None:
                freeform = any(c["kind"] == "generated-test" and c["freeform"] for c in criteria)
                threshold = 0.9 if freeform else 0.8
                mutants = _get(mres, "mutants")
                killed = _get(mres, "killed")

        drift = _drift_findings(root_abs, comp_dir / "interface", code_dir, module)
        failed = (
            _any_failed(criteria, entries)
            or bool(drift)
            or error is not None
            or (score is not None and score < threshold)
        )
        return VerificationReport(
            component_id=component_id,
            criteria=entries,
            requirement_results=_requirement_results(declared, entries),
            interface_drift=bool(drift),
            interface_drift_findings=drift,
            mutation_score=score,
            mutation_error=error,
            mutation_threshold=threshold,
            mutation_mutants=mutants,
            mutation_killed=killed,
            mutation_survivors=survivors,
            assets=list(_get(env, "assets")),
            drivers=list(_get(env, "drivers")),
            containment=note,
            overall="fail" if failed else "pass",
        )
    finally:
        _get(env, "close")()


# --------------------------------------------------------------------------
# CLI


def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    component_id = None
    repo_root = "."
    fmt = "text"
    i = 0
    while i < len(args):
        tok = args[i]
        name, eq, value = tok.partition("=")
        if name in ("--repo-root", "--format"):
            if not eq:
                if i + 1 >= len(args):
                    return _usage(f"{name} needs a value")
                i += 1
                value = args[i]
            if name == "--repo-root":
                repo_root = value
            else:
                fmt = value
        elif tok.startswith("-") or component_id is not None:
            return _usage(f"unknown argument: {tok}")
        else:
            component_id = tok
        i += 1
    if component_id is None:
        return _usage("missing <component-id>")
    if fmt not in ("json", "text"):
        return _usage(f"invalid --format: {fmt}")
    slug = component_id.removeprefix("comp-")
    if not (Path(repo_root) / "specs" / "components" / slug / "component.md").is_file():
        return _usage(f"no specs/components/{slug}/component.md")
    report = verify(component_id, Path(repo_root))
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2, default=str))
    else:
        print(f"{report.component_id}: {report.overall}")
        for c in report.criteria:
            print(f"  {c['id']}: {c['result']}")
        for finding in report.interface_drift_findings:
            print(f"  interface drift: {finding}")
    return 0 if report.overall == "pass" else 1
