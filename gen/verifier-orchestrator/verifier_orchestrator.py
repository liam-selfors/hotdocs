"""Verifier orchestrator: runs every verification gate against one component.

Dispatches each acceptance criterion by its `kind`, runs the interface
drift check and the mutation score, and produces one `VerificationReport`.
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
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

_CODE_KINDS = ("compiled", "generated-test")
_USAGE = (
    "usage: hotdocs verify-component <component-id> "
    "[--repo-root=<dir>] [--format=json|text]"
)
_REFUSAL = (
    "not run while test runs are not contained: {}; a test that must signal "
    "such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold "
    "the call only as text it never runs"
)

_AC_RE = re.compile(r"^# (AC-[A-Z0-9-]+[a-z]?)", re.M)
_COVERS_RE = re.compile(r"Covers:[\s*`]*(?:@covers:)?([RP]-[A-Za-z0-9-]*[A-Za-z0-9])")
_KIND_RE = re.compile(r"^Kind: *`?(compiled|generated-test|llm-judge)", re.M)
_GHERKIN_RE = re.compile(r"^```gherkin\s*$", re.M)
_SCREENSHOTS_RE = re.compile(r"^Screenshots:", re.M)
_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---", re.S)
_DOC_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\(")
_PARAM_RE = re.compile(r"\s*\**\s*([A-Za-z_][A-Za-z0-9_]*)")


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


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
    covers: str
    kind: str
    file: str
    freeform: bool
    advisory: bool


# ---------------------------------------------------------------- loading


def _tool_root() -> Path:
    here = Path(__file__).absolute()
    return next(p.parent for p in here.parents if p.name == "gen")


def _root_key(repo_root: Path) -> str:
    return hashlib.sha256(str(Path(repo_root).absolute()).encode("utf-8")).hexdigest()[:16]


def _module_file(directory: Path, module_name: str) -> Path:
    package = directory / module_name / "__init__.py"
    return package if package.is_file() else directory / f"{module_name}.py"


def _exec_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root: Path, rel_dir: str, module_name: str):
    directory = Path(repo_root) / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    name = f"_hotdocs_vo_dep_{module_name}_{_root_key(repo_root)}"
    return _exec_module(name, _module_file(directory, module_name))


# ---------------------------------------------------------------- parsing


def _frontmatter(text: str) -> dict:
    match = _FRONTMATTER_RE.match(text)
    body = match.group(1) if match else ""
    fields = {}
    for line in body.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


def _read_criteria(acceptance_dir: Path, slug: str) -> list:
    criteria = []
    for path in sorted(acceptance_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        heading = _AC_RE.search(text)
        if heading is None:
            continue
        covers = _COVERS_RE.search(text)
        kind_match = _KIND_RE.search(text, covers.end())
        kind = kind_match.group(1) if kind_match else "compiled"
        criteria.append(_Criterion(
            id=heading.group(1),
            covers=covers.group(1),
            kind=kind,
            file=f"specs/components/{slug}/acceptance/{path.name}",
            freeform=_GHERKIN_RE.search(text) is None,
            advisory=kind == "llm-judge" and _SCREENSHOTS_RE.search(text) is not None,
        ))
    return criteria


# ---------------------------------------------------------------- drift


def _param_names(text: str, start: int) -> list:
    depth = 0
    quote = None
    current = ""
    parts = []
    for ch in text[start:]:
        if quote is not None:
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(current)
            current = ""
            continue
        current += ch
    parts.append(current)
    names = []
    for part in parts:
        match = _PARAM_RE.match(part)
        if match:
            names.append(match.group(1))
    return names


def _block_callables(lines: list) -> list:
    text = "\n".join(lines)
    found = []
    offset = 0
    for line in lines:
        match = _DOC_RE.match(line)
        if match:
            found.append((match.group(0)[:-1], _param_names(text, offset + match.end())))
        offset += len(line) + 1
    return found


def _documented_callables(text: str) -> list:
    callables = []
    in_fence = False
    block = None
    for line in text.splitlines():
        if line.startswith("```"):
            if in_fence:
                if block is not None:
                    callables.extend(_block_callables(block))
                in_fence = False
                block = None
            else:
                in_fence = True
                block = [] if line.strip() == "```" else None
        elif block is not None:
            block.append(line)
    return callables


def _resolve(module, dotted: str):
    obj = module
    for part in dotted.split("."):
        obj = getattr(obj, part)
    return obj


def _drift(repo_root: Path, code_dir: Path, module_name: str, interface_dir: Path) -> list:
    path = _module_file(code_dir, module_name)
    rel = path.relative_to(repo_root).as_posix()
    try:
        module = _exec_module(f"_hotdocs_vo_code_{module_name}_{_root_key(repo_root)}", path)
    except Exception as exc:
        return [f"{rel} could not be loaded: {type(exc).__name__}"]
    findings = []
    for doc in ("library.md", "cli.md"):
        doc_path = interface_dir / doc
        text = doc_path.read_text(encoding="utf-8") if doc_path.is_file() else ""
        for name, params in _documented_callables(text):
            documented = f"{name}({', '.join(params)}) is documented, but"
            try:
                obj = _resolve(module, name)
            except AttributeError:
                finding = f"{documented} {rel} does not define it"
            else:
                try:
                    generated = list(inspect.signature(obj).parameters)
                except Exception:
                    finding = f"{documented} {name} in {rel} has no readable signature"
                else:
                    if generated == params:
                        continue
                    finding = f"{documented} {rel} defines {name}({', '.join(generated)})"
            if finding not in findings:
                findings.append(finding)
    return findings


# ---------------------------------------------------------------- results


def _failed(origin: str, message: str, expected=None, actual=None) -> dict:
    return {
        "result": "fail",
        "failure_detail": {"message": message, "expected": expected, "actual": actual},
        "failure_origin": origin,
    }


def _literal(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def _compared(text: str):
    """(expected, actual) from the first `assert` line pytest rendered."""
    for line in text.splitlines():
        stripped = line.strip().removeprefix("AssertionError: ")
        if stripped.startswith("assert "):
            try:
                node = ast.parse(stripped[len("assert "):], mode="eval").body
            except SyntaxError:
                return None, None
            if not (isinstance(node, ast.Compare) and len(node.ops) == 1):
                return None, None
            left = _literal(node.left)
            right = _literal(node.comparators[0])
            if isinstance(node.ops[0], ast.In):
                return left, right
            return right, left
    return None, None


def _junit_cases(xml_path: Path) -> list:
    if not xml_path.is_file():
        return []
    cases = []
    for case in ET.parse(xml_path).iter("testcase"):
        bad = [child for child in case if child.tag in ("failure", "error", "skipped")]
        message = bad[0].get("message", "") if bad else ""
        cases.append((case.get("name", "").split("[")[0], bool(bad), message))
    return cases


def _test_names(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


# ---------------------------------------------------------------- verification


class _Verification:
    def __init__(self, component_id, repo_root, judge, test_author):
        self.component_id = component_id
        self.repo_root = Path(repo_root)
        self.judge = judge
        self.test_author = test_author
        self.slug = component_id.removeprefix("comp-")
        self.module_name = self.slug.replace("-", "_")
        self.comp_dir = self.repo_root / "specs" / "components" / self.slug
        self._deps = {}
        self.interpreter = sys.executable
        self.pytest_args = []
        self.plugin_path = []
        self.extra_env = {}
        self.prefix = []
        self.contained_env = {}
        self.check_signals = False
        self.code_files = []
        self.code_dir = self.repo_root / "gen" / self.slug
        self.env_ok = True
        self.env_failure = None
        self.asset_paths = []
        self.driver_names = []
        self.passing = []
        self._compile_outputs = None
        self._sealed_runs = {}

    def dep(self, slug, rel_dir):
        if slug not in self._deps:
            self._deps[slug] = _load_dependency(self.repo_root, rel_dir, slug.replace("-", "_"))
        return self._deps[slug]

    def run_env(self):
        return self.dep("run-environment", "gen/run-environment")

    # -- one pytest run

    def run_pytest(self, test_file: Path) -> dict:
        timeout = DEFAULT_TEST_TIMEOUT
        run_env = self.run_env()
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "junit.xml"
            out_path = Path(tmp) / "output.txt"
            env = dict(os.environ)
            env.update(self.extra_env)
            env["PYTHONPATH"] = os.pathsep.join([str(self.code_dir.absolute()), *self.plugin_path])
            token = secrets.token_hex(16)
            inherited = os.environ.get("HOTDOCS_RUNS")
            env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
            env.update(self.contained_env)
            command = [
                *self.prefix, self.interpreter, "-m", "pytest", str(test_file),
                *self.pytest_args, f"--junitxml={xml_path}",
            ]
            timed_out = False
            with open(out_path, "w", encoding="utf-8") as out:
                proc = subprocess.Popen(
                    command, cwd=str(self.repo_root), env=env, stdout=out,
                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
                try:
                    try:
                        proc.wait(timeout=timeout)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                finally:
                    if proc.poll() is None:
                        run_env.kill_tree(proc.pid)
                    run_env.end_marked(token, proc.pid)
                    proc.wait()
            output = out_path.read_text(encoding="utf-8", errors="replace")
            cases = _junit_cases(xml_path)
        if timed_out:
            fallback = f"test run timed out after {timeout} seconds"
        else:
            fallback = f"pytest exited with code {proc.returncode}"
        return {
            "passed": not timed_out and proc.returncode == 0,
            "timed_out": timed_out,
            "fallback": fallback,
            "output": output,
            "cases": cases,
        }

    @staticmethod
    def detail(run: dict, accept) -> tuple:
        if not run["timed_out"]:
            for name, failed, message in run["cases"]:
                if failed and accept(name):
                    return message, message.splitlines()[0].removeprefix("AssertionError: ") if message else run["fallback"]
        return "", run["fallback"]

    # -- unsealed criteria

    def run_criterion(self, criterion: _Criterion, test_file: Path) -> dict:
        if self.check_signals:
            findings = self.run_env().unsafe_signals([*self.code_files, test_file.resolve()])
            if findings:
                return _failed("environment", _REFUSAL.format(findings[0]))
        run = self.run_pytest(test_file)
        if run["passed"]:
            return {"result": "pass"}
        full, message = self.detail(run, lambda name: True)
        expected, actual = _compared(full)
        origin = "implementation"
        if criterion.kind == "generated-test" and "DriverMisuse: " in run["output"]:
            self.dep("test-supply", "gen/test-supply").discard(
                self.component_id, criterion.id, self.repo_root)
            origin = "test"
        return _failed(origin, message, expected, actual)

    def compiled(self, criterion: _Criterion, entry: dict) -> None:
        if self._compile_outputs is None:
            compiler = self.dep("criterion-compiler", "pipeline/criterion-compiler")
            report = compiler.compile(self.component_id, self.repo_root)
            self._compile_outputs = {_get(o, "criterion_id"): o for o in _get(report, "outputs")}
        output = self._compile_outputs.get(criterion.id)
        if _get(output, "status") != "compiled":
            message = _get(output, "message") or f"criterion-compiler did not compile {criterion.id}"
            entry.update(_failed("test", message))
            return
        test_file = (self.repo_root / _get(output, "file")).absolute()
        entry.update(self.run_criterion(criterion, test_file))

    def generated(self, criterion: _Criterion, entry: dict, index: int) -> None:
        supplied = self.dep("test-supply", "gen/test-supply").supply(
            self.component_id, criterion.id, self.repo_root,
            test_author=self.test_author, interpreter=self.interpreter,
            assets=self.asset_paths, drivers=self.driver_names,
        )
        if _get(supplied, "authored"):
            entry["test_authoring"] = _get(supplied, "test_authoring")
        if _get(supplied, "failure_origin") == "test":
            entry.update(_failed("test", _get(supplied, "failure_message")))
            return
        test_file = (self.repo_root / _get(supplied, "path")).absolute()
        outcome = self.run_criterion(criterion, test_file)
        entry.update(outcome)
        if outcome["result"] == "pass":
            self.passing.append((index, str(test_file)))

    # -- sealed criteria

    def sealed_criterion(self, criterion: _Criterion, entry: dict, files: list) -> None:
        target = "test_" + criterion.id.lower().replace("-", "_")

        def matches(name):
            return name == target or name.startswith(target + "_")

        matched = [f for f in files if any(matches(n) for n in _test_names(f))]
        if not matched:
            entry.update(_failed("implementation", "no characterization test"))
            return
        for path in matched:
            if path not in self._sealed_runs:
                self._sealed_runs[path] = self.run_pytest(path.absolute())
            run = self._sealed_runs[path]
            cases = [failed for name, failed, _ in run["cases"] if matches(name)]
            if not cases or any(cases):
                full, message = self.detail(run, matches)
                expected, actual = _compared(full)
                entry.update(_failed("implementation", message, expected, actual))
                return
        entry["result"] = "pass"

    # -- judging

    def judged(self, criterion: _Criterion) -> dict:
        if self.judge is None:
            return {"result": "skipped", "rationale": None}
        assembler = self.dep("spec-bundle-assembler", "gen/spec-bundle-assembler")
        bundle = assembler.assemble_criterion(self.component_id, criterion.id, self.repo_root)
        outcome = self.judge(bundle)
        value = _get(outcome, "result")
        if value is None:
            value = _get(outcome, "verdict")
        if value is None:
            value = outcome
        return {"result": "pass" if value in (True, "pass") else "fail",
                "rationale": _get(outcome, "rationale")}

    def handle_code(self, criterion: _Criterion, index: int, handler) -> dict:
        entry = {}
        try:
            handler(criterion, entry, index)
        except Exception as exc:
            entry.update(_failed(
                "environment", f"{criterion.file}: {type(exc).__name__}: {exc}"))
        return entry

    # -- the whole verification

    def run(self) -> VerificationReport:
        fields = _frontmatter((self.comp_dir / "component.md").read_text(encoding="utf-8"))
        criteria = _read_criteria(self.comp_dir / "acceptance", self.slug)
        entries = [{} for _ in criteria]
        if fields.get("sealed") == "true":
            parts = self.run_sealed(criteria, entries, fields.get("source_path"))
        else:
            parts = self.run_unsealed(criteria, entries)
        findings, mutation, assets, drivers, note = parts
        score, error, threshold, mutants, killed, survivors = mutation

        report_criteria = []
        for criterion, entry in zip(criteria, entries):
            report_criteria.append({
                "id": criterion.id, "covers": criterion.covers, "kind": criterion.kind, **entry,
            })

        requirement_results = {}
        for path in sorted((self.comp_dir / "requirements").glob("R-*.md")):
            results = [c["result"] for c in report_criteria if c["covers"] == path.stem]
            requirement_results[path.stem] = "pass" if all(r == "pass" for r in results) else "fail"

        failed = any(c["result"] == "fail" and not criterion.advisory
                     for criterion, c in zip(criteria, report_criteria))
        mutation_failed = error is not None or (score is not None and score < threshold)
        overall = "fail" if failed or findings or mutation_failed else "pass"
        return VerificationReport(
            component_id=self.component_id,
            criteria=report_criteria,
            requirement_results=requirement_results,
            interface_drift=bool(findings),
            interface_drift_findings=findings,
            mutation_score=score,
            mutation_error=error,
            mutation_threshold=threshold,
            mutation_mutants=mutants,
            mutation_killed=killed,
            mutation_survivors=survivors,
            assets=assets,
            drivers=drivers,
            containment=note,
            overall=overall,
        )

    def judge_all(self, criteria: list, entries: list) -> None:
        for index, criterion in enumerate(criteria):
            if criterion.kind == "llm-judge":
                entries[index].update(self.judged(criterion))

    def run_sealed(self, criteria: list, entries: list, source_path: str):
        self.code_dir = self.repo_root / source_path
        if self.code_dir.is_dir():
            findings = _drift(self.repo_root, self.code_dir, self.module_name,
                              self.comp_dir / "interface")
        else:
            findings = [f"{source_path} does not exist"]
        files = sorted((self.repo_root / "verification" / self.slug).glob("test_*.py"))
        for index, criterion in enumerate(criteria):
            if criterion.kind in _CODE_KINDS:
                entries[index] = self.handle_code(
                    criterion, index, lambda c, e, i: self.sealed_criterion(c, e, files))
        self.judge_all(criteria, entries)
        return findings, (None, None, None, None, None, []), [], [], None

    def run_unsealed(self, criteria: list, entries: list):
        run_env = self.run_env()
        env = run_env.prepare(self.component_id, self.repo_root)
        try:
            return self.run_prepared(criteria, entries, run_env, env)
        finally:
            _get(env, "close")()

    def run_prepared(self, criteria: list, entries: list, run_env, env):
        findings = _drift(self.repo_root, self.code_dir, self.module_name,
                          self.comp_dir / "interface")
        code = [c for c in criteria if c.kind in _CODE_KINDS]
        note = None
        if code:
            containment = run_env.containment()
            note = _get(containment, "note")
            self.prefix = list(_get(containment, "prefix")())
            self.contained_env = {"HOTDOCS_CONTAINED": "1"}
            if not _get(containment, "contained"):
                self.check_signals = True
                self.code_files = sorted(p.resolve() for p in self.code_dir.rglob("*.py"))
        self.env_ok = bool(_get(env, "ok"))
        if self.env_ok:
            self.interpreter = _get(env, "interpreter")
            self.pytest_args = list(_get(env, "pytest_args")())
            self.plugin_path = [str(_get(env, "plugin_dir"))]
            self.extra_env = dict(_get(env, "env_for")(self.code_dir.absolute()))
            self.asset_paths = [_get(a, "path") for a in list(_get(env, "assets"))[1:]]
            self.driver_names = list(_get(env, "driver_fixtures")())

        for index, criterion in enumerate(criteria):
            if criterion.kind not in _CODE_KINDS:
                continue
            if not self.env_ok:
                entries[index] = _failed("environment", _get(env, "failure_message"))
            elif criterion.kind == "compiled":
                entries[index] = self.handle_code(
                    criterion, index, lambda c, e, i: self.compiled(c, e))
            else:
                entries[index] = self.handle_code(criterion, index, self.generated)

        self.judge_all(criteria, entries)

        mutation = (None, None, None, None, None, [])
        if self.env_ok:
            mutation = self.mutation(criteria, entries, env)
        return findings, mutation, list(_get(env, "assets")), list(_get(env, "drivers")), note

    def mutation(self, criteria: list, entries: list, env):
        tests = [path for _, path in self.passing]
        index_of = {path: index for index, path in self.passing}
        scorer = self.dep("mutation-scorer", "gen/mutation-scorer")
        result = scorer.score(self.component_id, self.repo_root, tests, env)
        faulty_output = _get(result, "faulty_output")
        for path in _get(result, "faulty_tests"):
            index = index_of[path]
            criterion = criteria[index]
            entry = entries[index]
            entry.update(_failed(
                "test", f"test fails in the mutation sandbox: {faulty_output[path]}"))
            try:
                self.dep("test-supply", "gen/test-supply").discard(
                    self.component_id, criterion.id, self.repo_root)
            except Exception as exc:
                entry.update(_failed(
                    "environment", f"{criterion.file}: {type(exc).__name__}: {exc}"))
        score = _get(result, "mutation_score")
        error = _get(result, "mutation_error")
        survivors = list(_get(result, "survivors"))
        if score is None:
            return score, error, None, None, None, survivors
        threshold = 0.9 if any(c.kind == "generated-test" and c.freeform for c in criteria) else 0.8
        return score, error, threshold, _get(result, "mutants"), _get(result, "killed"), survivors


def verify(component_id: str, repo_root: Path, judge=None, test_author=None) -> VerificationReport:
    return _Verification(component_id, repo_root, judge, test_author).run()


# ---------------------------------------------------------------- CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    values = {"--repo-root": ".", "--format": "text"}
    component_id = None
    i = 0
    while i < len(args):
        arg = args[i]
        flag, eq, value = arg.partition("=")
        if flag in values and eq:
            values[flag] = value
        elif arg in values:
            if i + 1 == len(args):
                return _usage_error(f"{arg} needs a value")
            i += 1
            values[arg] = args[i]
        elif component_id is None and not arg.startswith("-"):
            component_id = arg
        else:
            return _usage_error(f"unknown argument: {arg}")
        i += 1
    if component_id is None:
        return _usage_error("missing <component-id>")
    fmt = values["--format"]
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(values["--repo-root"])
    slug = component_id.removeprefix("comp-")
    if not (repo_root / "specs" / "components" / slug / "component.md").is_file():
        return _usage_error(f"no specs/components/{slug}/component.md")
    report = verify(component_id, repo_root)
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{report.component_id}: {report.overall}")
        for criterion in report.criteria:
            print(f"  {criterion['id']}: {criterion['result']}")
        for finding in report.interface_drift_findings:
            print(f"  interface drift: {finding}")
    return 0 if report.overall == "pass" else 1
