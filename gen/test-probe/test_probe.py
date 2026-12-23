"""Checks a generated test file for defects of its own before it runs against real code."""

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import pyflakes.api
import pyflakes.messages

GATE_VERSION = "test-probe@1.6.0"

_TARGET = "test_probe_target.py"

_STUB_SOURCE = '''class HotdocsProbeStubReached(BaseException):
    pass


class _Stub:
    def __init__(self, name):
        self._name = name

    def __call__(self, *args, **kwargs):
        raise HotdocsProbeStubReached(self._name)

    def __getattr__(self, name):
        return _Stub(self._name + "." + name)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Stub(name)
'''

_ASSET_PLUGIN_SOURCE = r'''import json
import os

import pytest


class HotdocsProbeStubReached(BaseException):
    pass


class HotdocsProbeUndeclaredAsset(KeyError):
    pass


def _reached(*args, **kwargs):
    raise HotdocsProbeStubReached("asset_runner")


def _declared(path):
    listed = os.environ.get("HOTDOCS_PROBE_ASSETS")
    if listed is not None:
        return path in json.loads(listed)
    parts = path.replace("\\", "/").split("/")
    return not (path.startswith("/") or parts[0] == "gen" or ".." in parts)


@pytest.fixture
def asset_runner():
    def runner(path):
        if not _declared(path):
            raise HotdocsProbeUndeclaredAsset(
                f"asset_runner: {path!r} is not a declared asset path")
        return _reached

    return runner


class _DriverStub:
    def __init__(self, name):
        self._name = name

    def __getattr__(self, name):
        raise HotdocsProbeStubReached(self._name + "." + name)


def _driver_fixture(name):
    @pytest.fixture(name=name)
    def fixture():
        return _DriverStub(name)

    return fixture


for _name in json.loads(os.environ.get("HOTDOCS_PROBE_DRIVERS", "[]")):
    globals()["_driver_" + _name] = _driver_fixture(_name)
'''

_FIND_SPEC_SCRIPT = (
    "import importlib.util, json, sys\n"
    "parts = json.loads(sys.argv[1])\n"
    "print(json.dumps([p for p in parts if importlib.util.find_spec(p) is None]))\n"
)

_REACHED = "HotdocsProbeStubReached"
_UNDECLARED = "HotdocsProbeUndeclaredAsset"
_SETUP_ASSERTION = 'failed on setup with "AssertionError"'
_BUG_PREFIXES = ("NameError", "UnboundLocalError", "ImportError", "ModuleNotFoundError")


@dataclass
class ProbeReport:
    ok: bool
    findings: list
    tests_run: int
    tests_reached: int

    def to_dict(self):
        return {
            "ok": self.ok,
            "findings": [dict(f) for f in self.findings],
            "tests_run": self.tests_run,
            "tests_reached": self.tests_reached,
        }


def _read(obj, key):
    if isinstance(obj, dict):
        value = obj.get(key)
    else:
        value = getattr(obj, key, None)
    return value or {}


def _finding(kind, line, message, severity="error"):
    return {"kind": kind, "severity": severity, "line": line, "message": message}


def _sorted(findings):
    return sorted(findings, key=lambda f: (f["line"] is None, f["line"] or 0, f["message"]))


class _Reporter:
    def __init__(self):
        self.messages = []

    def flake(self, message):
        self.messages.append(message)


def _check_pyflakes(test_source):
    reporter = _Reporter()
    pyflakes.api.check(test_source, _TARGET, reporter)
    return [
        _finding("undefined_name", m.lineno, f"undefined name '{m.message_args[0]}'")
        for m in reporter.messages
        if isinstance(m, pyflakes.messages.UndefinedName)
    ]


def _catches_import_error(handler_type):
    nodes = handler_type.elts if isinstance(handler_type, ast.Tuple) else [handler_type]
    return any(
        isinstance(n, ast.Name) and n.id in ("ImportError", "ModuleNotFoundError")
        for n in nodes
    )


def _collect_imports(node, guarded, out):
    if isinstance(node, ast.Try):
        body_guarded = guarded or any(_catches_import_error(h.type) for h in node.handlers)
        for child in node.body:
            _collect_imports(child, body_guarded, out)
        for child in node.handlers + node.orelse + node.finalbody:
            _collect_imports(child, guarded, out)
        return
    if not guarded:
        if isinstance(node, ast.Import):
            for alias in node.names:
                out.append((node.lineno, alias.name.split(".")[0]))
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            out.append((node.lineno, node.module.split(".")[0]))
    for child in ast.iter_child_nodes(node):
        _collect_imports(child, guarded, out)


def _check_imports(tree, module_names, fixtures, interpreter):
    imports = []
    _collect_imports(tree, False, imports)
    remaining = [
        (line, part)
        for line, part in imports
        if part not in module_names
        and part not in sys.stdlib_module_names
        and not (part == "hotdocs_fixtures" and fixtures)
    ]
    parts = sorted({part for _, part in remaining})
    if not parts:
        return []
    if interpreter is None:
        missing = {p for p in parts if importlib.util.find_spec(p) is None}
    else:
        proc = subprocess.run(
            [interpreter, "-c", _FIND_SPEC_SCRIPT, json.dumps(parts)],
            capture_output=True,
            text=True,
        )
        missing = set(json.loads(proc.stdout))
    return [
        _finding("unknown_import", line, f"cannot import '{part}'")
        for line, part in remaining
        if part in missing
    ]


def _split_params(inner):
    params = []
    depth = 0
    current = ""
    for c in inner:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            params.append(current)
            current = ""
        else:
            current += c
    params.append(current)
    names = [re.split(r"[:=]", p)[0].strip() for p in params]
    return sum(1 for n in names if n not in ("", "*", "/", "self"))


def _signatures(dependency_interfaces):
    sigs = {}
    for component_id, text in dependency_interfaces.items():
        for m in re.finditer(r"([A-Za-z_]\w*)\s*\(", text):
            start = m.end()
            depth = 1
            i = start
            while i < len(text) and depth:
                c = text[i]
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    depth -= 1
                i += 1
            if depth:
                continue
            if not re.match(r"\s*->", text[i:]):
                continue
            count = _split_params(text[start:i - 1])
            sigs.setdefault(m.group(1), []).append((component_id, count))
    return sigs


def _arity(fn):
    a = fn.args
    if a.vararg or a.kwarg:
        return None
    return len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs)


def _check_fake(sigs, name, fn, line):
    n = _arity(fn)
    entries = sigs[name]
    if n is None or any(m == n for _, m in entries):
        return []
    component_id, m = entries[0]
    return [_finding(
        "fake_signature_mismatch",
        line,
        f"{name} takes {n} parameters; the interface of {component_id} gives {m}",
    )]


def _check_fakes(tree, dependency_interfaces):
    sigs = _signatures(dependency_interfaces)
    findings = []
    func_types = (ast.FunctionDef, ast.AsyncFunctionDef)

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                inner = ast.parse(node.value)
            except SyntaxError:
                continue
            for fn in inner.body:
                if isinstance(fn, func_types) and fn.name in sigs:
                    findings += _check_fake(sigs, fn.name, fn, node.lineno + fn.lineno - 1)

    defs = {n.name: n for n in tree.body if isinstance(n, func_types)}
    for n in tree.body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and isinstance(n.value, ast.Name) and n.value.id in defs):
            defs[n.targets[0].id] = defs[n.value.id]

    installs = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and len(node.args) == 3
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)
                and isinstance(node.args[2], ast.Name)):
            f = node.func
            if ((isinstance(f, ast.Attribute) and f.attr == "setattr"
                 and isinstance(f.value, ast.Name) and f.value.id == "monkeypatch")
                    or (isinstance(f, ast.Name) and f.id == "setattr")):
                installs.append((node.args[1].value, node.args[2].id))
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
            for t in node.targets:
                if isinstance(t, ast.Attribute):
                    installs.append((t.attr, node.value.id))

    seen = set()
    for name, fn_name in installs:
        if fn_name in defs and name in sigs:
            fn = defs[fn_name]
            key = (fn.lineno, name)
            if key in seen:
                continue
            seen.add(key)
            findings += _check_fake(sigs, name, fn, fn.lineno)
    return findings


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def _stub_run(test_source, module_names, fixtures, timeout, interpreter, assets, drivers):
    tmp = tempfile.mkdtemp()
    try:
        _write(os.path.join(tmp, _TARGET), test_source)
        for name in module_names:
            _write(os.path.join(tmp, f"{name}.py"), _STUB_SOURCE)
        _write(os.path.join(tmp, "hotdocs_probe_assets.py"), _ASSET_PLUGIN_SOURCE)
        if fixtures:
            pkg = os.path.join(tmp, "hotdocs_fixtures")
            os.mkdir(pkg)
            _write(os.path.join(pkg, "__init__.py"), "")
            for name, text in fixtures.items():
                _write(os.path.join(pkg, f"{name}.py"), text)

        env = os.environ.copy()
        env["PYTHONPATH"] = tmp
        if assets is not None:
            env["HOTDOCS_PROBE_ASSETS"] = json.dumps(assets)
        else:
            env.pop("HOTDOCS_PROBE_ASSETS", None)
        env["HOTDOCS_PROBE_DRIVERS"] = json.dumps(drivers or [])

        report_path = os.path.join(tmp, "report.xml")
        cmd = [
            interpreter or sys.executable, "-m", "pytest", "-q",
            "-p", "no:cacheprovider", "--noconftest",
            "-p", "hotdocs_probe_assets",
            f"--junitxml={report_path}", _TARGET,
        ]
        try:
            proc = subprocess.run(
                cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return [_finding("probe_timeout", None,
                             f"stub run exceeded {timeout} seconds")], 0, 0

        lines = [l.strip() for l in (proc.stdout or "").splitlines() if l.strip()]
        last_line = lines[-1] if lines else ""

        testcases = []
        if os.path.exists(report_path):
            testcases = list(ET.parse(report_path).getroot().iter("testcase"))

        collection_failed = any(
            child.tag == "error" and child.get("message") == "collection failure"
            for tc in testcases for child in tc
        )
        if collection_failed or not testcases or proc.returncode in (2, 3, 4):
            return [_finding("collection_error", None, last_line)], 0, 0

        findings = []
        reached = 0
        setup_reached = False
        for tc in testcases:
            name = tc.get("name", "")
            children = [c for c in tc if c.tag in ("failure", "error")]
            if not children:
                if not any(c.tag == "skipped" for c in tc):
                    findings.append(_finding(
                        "vacuous", None,
                        f"{name} passed without reaching the code under test", "warn"))
                continue
            undeclared = [c for c in children if _UNDECLARED in c.get("message", "")]
            if undeclared:
                findings.append(_finding(
                    "test_bug", None, f"{name}: {undeclared[0].get('message', '')}"))
                continue
            reaching = [c for c in children if _REACHED in c.get("message", "")]
            if reaching:
                reached += 1
                if any(c.tag == "error" for c in reaching):
                    setup_reached = True
                continue
            child = children[0]
            message = child.get("message", "")
            if child.tag == "error" and message == _SETUP_ASSERTION and setup_reached:
                continue
            if child.tag == "error" or message.startswith(_BUG_PREFIXES):
                findings.append(_finding("test_bug", None, f"{name}: {message}"))
        return findings, len(testcases), reached
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,
          interpreter=None, assets=None, drivers=None):
    module_names = [module_name] if isinstance(module_name, str) else list(module_name)
    dependency_interfaces = _read(criterion_bundle, "dependency_interfaces")
    fixtures = _read(criterion_bundle, "fixtures")

    try:
        tree = ast.parse(test_source)
    except SyntaxError as exc:
        return ProbeReport(False, [_finding("syntax_error", exc.lineno, str(exc.msg))], 0, 0)

    findings = []
    findings += _sorted(_check_pyflakes(test_source))
    findings += _sorted(_check_imports(tree, module_names, fixtures, interpreter))
    findings += _sorted(_check_fakes(tree, dependency_interfaces))

    tests_run = 0
    tests_reached = 0
    if not any(f["severity"] == "error" for f in findings):
        run_findings, tests_run, tests_reached = _stub_run(
            test_source, module_names, fixtures, timeout, interpreter, assets, drivers)
        findings += _sorted(run_findings)

    ok = not any(f["severity"] == "error" for f in findings)
    return ProbeReport(ok, findings, tests_run, tests_reached)
