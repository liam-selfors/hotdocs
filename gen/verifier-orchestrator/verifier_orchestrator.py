"""Verifier orchestrator: runs every verification gate against one component.

Dispatches each acceptance criterion by its ``kind`` (``compiled``,
``generated-test``, ``llm-judge``), runs the interface drift check and the
mutation score, and produces one structured ``VerificationReport``.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import inspect
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

USAGE = "usage: hotdocs verify-component <component-id> [--repo-root=<dir>] [--format=json|text]"

_TESTABLE = ("compiled", "generated-test")
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal such a PID "
    "needs a box (sandbox-exec, unshare or bwrap), or must hold the call only as text it never runs"
)

_ID_RE = re.compile(r"^#\s+(AC-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)", re.M)
_COVERS_RE = re.compile(r"Covers:\W*([RP]-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)")
_KIND_RE = re.compile(r"^\W*Kind:\s*`?([a-z-]+)", re.M)
_GHERKIN_RE = re.compile(r"^\s*```gherkin\s*$", re.M)
_SCREENSHOTS_RE = re.compile(r"^Screenshots:", re.M)
_CALL_RE = re.compile(r"^([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\(")
_E_RE = re.compile(r"^E\s+(.*?)\s*$", re.M)

_MISSING = object()


@dataclasses.dataclass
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


@dataclasses.dataclass
class _Criterion:
    id: str
    covers: str | None
    kind: str
    rel: str
    text: str


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root() -> Path:
    here = Path(os.path.abspath(__file__))
    return next(parent.parent for parent in here.parents if parent.name == "gen")


def _module_file(directory: Path, module: str) -> Path:
    flat = directory / f"{module}.py"
    if flat.is_file():
        return flat
    package = directory / module / "__init__.py"
    return package if package.is_file() else flat


def _load_path(path: Path, base: str):
    name = f"_hotdocs_vo_{base}_{uuid.uuid4().hex}"
    locations = [str(path.parent)] if path.name == "__init__.py" else None
    spec = importlib.util.spec_from_file_location(name, str(path), submodule_search_locations=locations)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dep(repo_root: Path, rel: str, module: str):
    directory = repo_root / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    return _load_path(_module_file(directory, module), module)


def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    fields = {}
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
    return fields


def _read_criteria(comp_dir: Path, slug: str) -> list:
    criteria = []
    for path in sorted((comp_dir / "acceptance").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        heading = _ID_RE.search(text)
        covers = _COVERS_RE.search(text)
        kind = _KIND_RE.search(text, covers.end() if covers else 0)
        criteria.append(
            _Criterion(
                id=heading.group(1),
                covers=covers.group(1) if covers else None,
                kind=kind.group(1) if kind else "compiled",
                rel=f"specs/components/{slug}/acceptance/{path.name}",
                text=text,
            )
        )
    return criteria


def _requirement_ids(comp_dir: Path) -> list:
    return [path.stem for path in sorted((comp_dir / "requirements").glob("*.md"))]


# ---------------------------------------------------------------- drift


def _params(text: str, start: int) -> list:
    parts = []
    current = []
    depth = 0
    quote = None
    for ch in text[start:]:
        if quote:
            current.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
            continue
        current.append(ch)
    parts.append("".join(current))
    names = []
    for part in parts:
        part = part.strip()
        if part in ("", "*", "/"):
            continue
        names.append(re.split(r"[:=]", part.lstrip("*"), maxsplit=1)[0].strip())
    return names


def _callables_in(lines: list) -> list:
    text = "\n".join(lines)
    found = []
    pos = 0
    for line in lines:
        match = _CALL_RE.match(line)
        if match:
            found.append((match.group(1), _params(text, pos + match.end())))
        pos += len(line) + 1
    return found


def _bare_block_callables(text: str) -> list:
    found = []
    in_block = False
    bare = False
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_block and bare:
                found.extend(_callables_in(lines))
            if not in_block:
                bare = stripped == "```"
                lines = []
            in_block = not in_block
            continue
        lines.append(line)
    return found


def _documented_callables(interface_dir: Path) -> list:
    found = []
    for name in ("library.md", "cli.md"):
        path = interface_dir / name
        if path.is_file():
            found.extend(_bare_block_callables(path.read_text(encoding="utf-8")))
    return found


def _drift(interface_dir: Path, code_dir: Path, module: str, repo_root: Path) -> list:
    path = _module_file(code_dir, module)
    rel = Path(os.path.relpath(path, repo_root)).as_posix()
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loaded = _load_path(path, module)
    except Exception as exc:
        return [f"{rel} could not be loaded: {type(exc).__name__}"]
    finally:
        sys.dont_write_bytecode = previous
    findings = []
    for name, params in _documented_callables(interface_dir):
        documented = f"{name}({', '.join(params)})"
        obj = loaded
        for part in name.split("."):
            obj = getattr(obj, part, _MISSING)
            if obj is _MISSING:
                break
        if obj is _MISSING:
            finding = f"{documented} is documented, but {rel} does not define it"
        else:
            try:
                generated = list(inspect.signature(obj).parameters)
            except Exception:
                finding = f"{documented} is documented, but {name} in {rel} has no readable signature"
            else:
                if generated == params:
                    continue
                finding = f"{documented} is documented, but {rel} defines {name}({', '.join(generated)})"
        if finding not in findings:
            findings.append(finding)
    return findings


# ---------------------------------------------------------------- failure details


def _compared(body: str):
    for op, containment in ((" == ", False), (" in ", True)):
        start = 0
        index = body.find(op, start)
        while index >= 0:
            try:
                left = ast.literal_eval(body[:index])
                right = ast.literal_eval(body[index + len(op):])
            except Exception:
                start = index + 1
                index = body.find(op, start)
                continue
            return (left, right) if containment else (right, left)
    return None


def _detail_from_output(output: str) -> dict:
    lines = _E_RE.findall(output)
    message = lines[0] if lines else "test failed"
    if message.startswith("AssertionError: "):
        message = message[len("AssertionError: "):]
    expected = actual = None
    for line in lines:
        if line.startswith("assert "):
            pair = _compared(line[len("assert "):])
            if pair is not None:
                expected, actual = pair
                break
    return {"message": message, "expected": expected, "actual": actual}


def _fail(entry: dict, origin: str, message, expected=None, actual=None) -> None:
    entry["result"] = "fail"
    entry["failure_detail"] = {"message": message, "expected": expected, "actual": actual}
    entry["failure_origin"] = origin


def _judge_outcome(outcome):
    if isinstance(outcome, dict):
        value = outcome.get("result", outcome.get("verdict"))
        rationale = outcome.get("rationale")
    else:
        value, rationale = outcome, None
    result = "pass" if str(value).lower() in ("pass", "true") else "fail"
    return result, rationale


# ---------------------------------------------------------------- verification


class _Verification:
    def __init__(self, component_id, repo_root, judge, test_author, mutate):
        self.component_id = component_id
        self.repo_root = repo_root
        self.judge = judge
        self.test_author = test_author
        self.mutate = mutate
        self.slug = component_id.removeprefix("comp-")
        self.module = self.slug.replace("-", "_")
        self.comp_dir = repo_root / "specs" / "components" / self.slug
        self.criteria = _read_criteria(self.comp_dir, self.slug)
        self.entries = [
            {"id": c.id, "covers": c.covers, "kind": c.kind, "result": None} for c in self.criteria
        ]
        self.modules = {}
        self.code_dir = None
        self.env = None
        self.cont = None
        self.tmp = None
        self._compiled = None
        self.test_paths = []
        self.assets = []
        self.drivers = []
        self.containment = None
        self.mutation_score = None
        self.mutation_error = None
        self.mutation_threshold = None
        self.mutation_mutants = None
        self.mutation_killed = None
        self.mutation_survivors = []

    # -- dependencies

    def dep(self, rel: str, module: str):
        key = (str(self.repo_root), module)
        if key not in self.modules:
            self.modules[key] = _load_dep(self.repo_root, rel, module)
        return self.modules[key]

    def run_env(self):
        return self.dep("gen/run-environment", "run_environment")

    def test_supply(self):
        return self.dep("gen/test-supply", "test_supply")

    # -- running

    def run(self, cmd: list, env: dict):
        runenv = self.run_env()
        token = secrets.token_hex(16)
        inherited = env.get("HOTDOCS_RUNS")
        env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
        timeout = DEFAULT_TEST_TIMEOUT
        timed_out = False
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.repo_root),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            try:
                output, _ = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                runenv.kill_tree(proc.pid)
                runenv.end_marked(token, proc.pid)
                output, _ = proc.communicate()
        finally:
            if proc.poll() is None:
                runenv.kill_tree(proc.pid)
            runenv.end_marked(token, proc.pid)
        return proc.returncode, output.decode("utf-8", "replace"), (timeout if timed_out else None)

    def fail_exception(self, i: int, exc: Exception) -> None:
        _fail(self.entries[i], "environment", f"{self.criteria[i].rel}: {type(exc).__name__}: {exc}")

    def discard(self, i: int) -> None:
        self.test_supply().discard(self.component_id, self.criteria[i].id, self.repo_root)

    # -- unsealed

    def compiled_outputs(self) -> dict:
        if self._compiled is None:
            try:
                compiler = self.dep("pipeline/criterion-compiler", "criterion_compiler")
                self.tmp = tempfile.mkdtemp()
                report = compiler.compile(self.component_id, self.repo_root, out_dir=Path(self.tmp))
                self._compiled = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
            except Exception as exc:
                self._compiled = exc
        if isinstance(self._compiled, Exception):
            raise self._compiled
        return self._compiled

    def run_criterion(self, i: int, path: str) -> None:
        criterion = self.criteria[i]
        entry = self.entries[i]
        if not _get(self.cont, "contained"):
            code_files = sorted(p.resolve() for p in self.code_dir.rglob("*.py"))
            found = self.run_env().unsafe_signals(code_files + [Path(path).resolve()])
            if found:
                _fail(entry, "environment", _REFUSAL.format(found[0]))
                return
        env = dict(os.environ)
        env.update(self.env.env_for(self.code_dir))
        env["PYTHONPATH"] = os.pathsep.join([str(self.code_dir), str(_get(self.env, "plugin_dir"))])
        env["HOTDOCS_CONTAINED"] = "1"
        cmd = list(self.cont.prefix()) + [
            _get(self.env, "interpreter"), "-m", "pytest", *self.env.pytest_args(), path,
        ]
        code, output, timeout = self.run(cmd, env)
        if code == 0 and timeout is None:
            entry["result"] = "pass"
            return
        if timeout is not None:
            detail = {"message": f"timed out after {timeout} seconds", "expected": None, "actual": None}
        else:
            detail = _detail_from_output(output)
        origin = "implementation"
        if "DriverMisuse: " in output:
            origin = "test"
        _fail(entry, origin, detail["message"], detail["expected"], detail["actual"])
        if origin == "test" and criterion.kind == "generated-test":
            self.discard(i)

    def handle(self, i: int) -> None:
        criterion = self.criteria[i]
        entry = self.entries[i]
        if criterion.kind == "compiled":
            output = self.compiled_outputs()[criterion.id]
            if _get(output, "status") != "compiled":
                _fail(entry, "implementation", _get(output, "message"))
                return
            path = str(self.repo_root / _get(output, "file"))
        else:
            supplied = self.test_supply().supply(
                self.component_id,
                criterion.id,
                self.repo_root,
                test_author=self.test_author,
                interpreter=_get(self.env, "interpreter"),
                assets=[_get(a, "path") for a in self.assets[1:]],
                drivers=list(self.env.driver_fixtures()),
            )
            authoring = _get(supplied, "test_authoring")
            if authoring is not None:
                entry["test_authoring"] = authoring
            if _get(supplied, "failure_origin") == "test":
                _fail(entry, "test", _get(supplied, "failure_message"))
                return
            path = str(_get(supplied, "path"))
            self.test_paths.append((i, path))
        self.run_criterion(i, path)

    def score(self) -> None:
        passing = [(i, p) for i, p in self.test_paths if self.entries[i]["result"] == "pass"]
        scorer = self.dep("gen/mutation-scorer", "mutation_scorer")
        result = scorer.score(self.component_id, self.repo_root, [p for _, p in passing], self.env)
        faulty = list(_get(result, "faulty_tests") or [])
        outputs = _get(result, "faulty_output") or {}
        for i, path in passing:
            if path in faulty:
                try:
                    _fail(
                        self.entries[i], "test",
                        "test fails in the mutation sandbox: " + str(outputs.get(path, "")),
                    )
                    self.discard(i)
                except Exception as exc:
                    self.fail_exception(i, exc)
        freeform = any(
            c.kind == "generated-test" and not _GHERKIN_RE.search(c.text) for c in self.criteria
        )
        self.mutation_score = _get(result, "mutation_score")
        self.mutation_error = _get(result, "mutation_error")
        self.mutation_survivors = list(_get(result, "survivors") or [])
        if self.mutation_score is not None:
            self.mutation_threshold = 0.9 if freeform else 0.8
            self.mutation_mutants = _get(result, "mutants")
            self.mutation_killed = _get(result, "killed")

    def unsealed(self) -> None:
        self.code_dir = self.repo_root / "gen" / self.slug
        runenv = self.run_env()
        env = runenv.prepare(self.component_id, self.repo_root)
        ok = _get(env, "ok")
        self.env = env
        self.assets = list(_get(env, "assets") or [])
        self.drivers = list(_get(env, "drivers") or [])
        try:
            testable = [i for i, c in enumerate(self.criteria) if c.kind in _TESTABLE]
            if testable:
                self.cont = runenv.containment()
                self.containment = _get(self.cont, "note")
            if not ok:
                for i in testable:
                    _fail(self.entries[i], "environment", _get(env, "failure_message"))
                return
            for i in testable:
                try:
                    self.handle(i)
                except Exception as exc:
                    self.fail_exception(i, exc)
            if self.mutate:
                self.score()
        finally:
            if ok:
                env.close()
            if self.tmp is not None:
                shutil.rmtree(self.tmp, ignore_errors=True)

    # -- sealed

    def sealed_cases(self, code_dir: Path):
        files = sorted(str(p) for p in (self.repo_root / "verification" / self.slug).glob("test_*.py"))
        if not files:
            return None, []
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "report.xml"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(code_dir)
            _, _, timeout = self.run(
                [sys.executable, "-m", "pytest", *files, f"--junitxml={xml_path}"], env
            )
            if timeout is not None:
                return timeout, []
            cases = []
            for case in ET.parse(str(xml_path)).getroot().iter("testcase"):
                bad = case.find("failure")
                if bad is None:
                    bad = case.find("error")
                failure = None if bad is None else (bad.text or "")
                cases.append((case.get("name", "").split("[")[0], failure))
        return None, cases

    def sealed_result(self, i: int, timeout, cases: list) -> None:
        entry = self.entries[i]
        if timeout is not None:
            _fail(entry, "implementation", f"timed out after {timeout} seconds")
            return
        prefix = "test_" + self.criteria[i].id.lower().replace("-", "_")
        matching = [f for name, f in cases if name == prefix or name.startswith(prefix + "_")]
        if not matching:
            _fail(entry, "test", "no characterization test")
            return
        failures = [f for f in matching if f is not None]
        if failures:
            detail = _detail_from_output(failures[0])
            _fail(entry, "implementation", detail["message"], detail["expected"], detail["actual"])
            return
        entry["result"] = "pass"

    def sealed(self, code_dir: Path) -> None:
        testable = [i for i, c in enumerate(self.criteria) if c.kind in _TESTABLE]
        if not testable:
            return
        try:
            outcome = self.sealed_cases(code_dir)
        except Exception as exc:
            outcome = exc
        for i in testable:
            try:
                if isinstance(outcome, Exception):
                    raise outcome
                self.sealed_result(i, *outcome)
            except Exception as exc:
                self.fail_exception(i, exc)

    # -- judging

    def judge_all(self) -> None:
        for criterion, entry in zip(self.criteria, self.entries):
            if criterion.kind != "llm-judge":
                continue
            if self.judge is None:
                entry["result"] = "skipped"
                entry["rationale"] = None
                continue
            assembler = self.dep("gen/spec-bundle-assembler", "spec_bundle_assembler")
            bundle = assembler.assemble_criterion(self.component_id, criterion.id, self.repo_root)
            entry["result"], entry["rationale"] = _judge_outcome(self.judge(bundle))


def verify(component_id: str, repo_root: Path, judge=None, test_author=None, *, mutate: bool = True) -> VerificationReport:
    repo_root = Path(os.path.abspath(repo_root))
    v = _Verification(component_id, repo_root, judge, test_author, mutate)
    frontmatter = _frontmatter(v.comp_dir / "component.md")
    source_path = frontmatter.get("source_path") if frontmatter.get("sealed") == "true" else None
    interface_dir = v.comp_dir / "interface"

    if source_path:
        code_dir = repo_root / source_path
        if code_dir.is_dir():
            findings = _drift(interface_dir, code_dir, v.module, repo_root)
        else:
            findings = [f"{source_path} does not exist"]
        v.sealed(code_dir)
    else:
        findings = _drift(interface_dir, repo_root / "gen" / v.slug, v.module, repo_root)
        v.unsealed()

    v.judge_all()

    requirement_results = {}
    for rid in _requirement_ids(v.comp_dir):
        covering = [e for e in v.entries if e["covers"] == rid]
        requirement_results[rid] = "pass" if all(e["result"] == "pass" for e in covering) else "fail"

    if mutate:
        criteria_failed = any(
            e["result"] == "fail"
            and not (c.kind == "llm-judge" and _SCREENSHOTS_RE.search(c.text))
            for c, e in zip(v.criteria, v.entries)
        )
    else:
        criteria_failed = any(e["result"] == "fail" for e in v.entries)

    failed = (
        criteria_failed
        or bool(findings)
        or v.mutation_error is not None
        or (v.mutation_score is not None and v.mutation_score < v.mutation_threshold)
    )

    return VerificationReport(
        component_id=component_id,
        criteria=v.entries,
        requirement_results=requirement_results,
        interface_drift=bool(findings),
        interface_drift_findings=findings,
        mutation_score=v.mutation_score,
        mutation_error=v.mutation_error,
        mutation_threshold=v.mutation_threshold,
        mutation_mutants=v.mutation_mutants,
        mutation_killed=v.mutation_killed,
        mutation_survivors=v.mutation_survivors,
        assets=v.assets,
        drivers=v.drivers,
        containment=v.containment,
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
    options = {"--repo-root": ".", "--format": "text"}
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in options:
            if not eq:
                if i + 1 >= len(args):
                    return _usage(f"{name} needs a value")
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
        lines = [f"{component_id}: {report.overall}"]
        lines += [f"  {c['id']}: {c['result']}" for c in report.criteria]
        lines += [f"  interface drift: {f}" for f in report.interface_drift_findings]
        print("\n".join(lines))
    return 0 if report.overall == "pass" else 1
