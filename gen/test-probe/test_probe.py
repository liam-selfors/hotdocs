"""Test Probe: checks a generated test file for defects of its own."""

import ast
import contextlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pyflakes.api
import pyflakes.messages

GATE_VERSION = "test-probe@1.7.0"

_TEST_FILE = "test_probe_target.py"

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

_PLUGIN_SOURCE = '''import json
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
    parts = path.replace("\\\\", "/").split("/")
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
    "parts = json.loads(sys.stdin.read())\n"
    "print(json.dumps([p for p in parts if importlib.util.find_spec(p) is None]))\n"
)

_IMPORT_ERRORS = {"ImportError", "ModuleNotFoundError"}
_BUG_PREFIXES = ("NameError", "UnboundLocalError", "ImportError", "ModuleNotFoundError")
_PARSE_ERRORS = (SyntaxError, ValueError, RecursionError, MemoryError)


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


def _get(obj, key):
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _finding(check, kind, line, message, severity="error"):
    return (check, {"kind": kind, "severity": severity, "line": line, "message": message})


def _report(entries, tests_run, tests_reached):
    entries = sorted(
        entries,
        key=lambda e: (e[0], e[1]["line"] if e[1]["line"] is not None else 0, e[1]["message"]),
    )
    findings = [f for _, f in entries]
    ok = not any(f["severity"] == "error" for f in findings)
    return ProbeReport(ok=ok, findings=findings, tests_run=tests_run, tests_reached=tests_reached)


# ---------------------------------------------------------------- pyflakes

class _Reporter:
    def __init__(self):
        self.messages = []

    def unexpectedError(self, filename, msg):
        pass

    def syntaxError(self, filename, msg, lineno, offset, text):
        pass

    def flake(self, message):
        self.messages.append(message)


def _check_pyflakes(test_source):
    reporter = _Reporter()
    pyflakes.api.check(test_source, _TEST_FILE, reporter)
    out = []
    for msg in reporter.messages:
        if isinstance(msg, pyflakes.messages.UndefinedName):
            out.append(_finding(2, "undefined_name", msg.lineno,
                                f"undefined name '{msg.message_args[0]}'"))
    return out


# ---------------------------------------------------------------- imports

def _catches_import(handler):
    t = handler.type
    names = t.elts if isinstance(t, ast.Tuple) else [t]
    return any(isinstance(n, ast.Name) and n.id in _IMPORT_ERRORS for n in names)


def _collect_imports(node, guarded, out):
    if isinstance(node, ast.Try):
        inner = guarded or any(_catches_import(h) for h in node.handlers)
        for child in node.body:
            _collect_imports(child, inner, out)
        for child in [*node.handlers, *node.orelse, *node.finalbody]:
            _collect_imports(child, guarded, out)
        return
    if isinstance(node, ast.Import) and not guarded:
        for alias in node.names:
            out.append((node.lineno, alias.name.split(".")[0]))
    elif isinstance(node, ast.ImportFrom) and not guarded and node.level == 0:
        out.append((node.lineno, node.module.split(".")[0]))
    for child in ast.iter_child_nodes(node):
        _collect_imports(child, guarded, out)


def _missing_parts(parts, interpreter):
    if interpreter is None:
        return {p for p in parts if importlib.util.find_spec(p) is None}
    proc = subprocess.run(
        [interpreter, "-c", _FIND_SPEC_SCRIPT],
        input=json.dumps(sorted(parts)),
        capture_output=True,
        text=True,
    )
    return set(json.loads(proc.stdout))


def _check_imports(tree, names, fixtures, interpreter):
    imports = []
    _collect_imports(tree, False, imports)
    known = set(names)
    if fixtures:
        known.add("hotdocs_fixtures")
    remaining = {
        part for _, part in imports
        if part not in known and part not in sys.stdlib_module_names
    }
    if not remaining:
        return []
    missing = _missing_parts(remaining, interpreter)
    return [
        _finding(3, "unknown_import", line, f"cannot import '{part}'")
        for line, part in imports
        if part in missing
    ]


# ---------------------------------------------------------------- fake arity

def _interface_signatures(dependency_interfaces):
    sigs = {}
    for component_id, text in dependency_interfaces.items():
        for m in re.finditer(r"([A-Za-z_]\w*)\(", text):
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
            if depth or not re.match(r"\s*->", text[i:]):
                continue
            try:
                fn = ast.parse(f"def _f({text[start:i - 1]}): pass").body[0]
            except SyntaxError:
                continue
            a = fn.args
            count = sum(1 for p in [*a.posonlyargs, *a.args, *a.kwonlyargs] if p.arg != "self")
            count += (a.vararg is not None) + (a.kwarg is not None)
            sigs.setdefault(m.group(1), []).append((component_id, count))
    return sigs


def _fake_arity(args):
    n = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
    return n, args.vararg is not None or args.kwarg is not None


def _check_fakes(tree, dependency_interfaces):
    sigs = _interface_signatures(dependency_interfaces)
    fakes = []  # (name, line, args)

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                module = ast.parse(node.value)
            except _PARSE_ERRORS:
                continue
            for d in module.body:
                if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)) and d.name in sigs:
                    fakes.append((d.name, node.lineno + d.lineno - 1, d.args))

    defs = {
        d.name: d for d in tree.body
        if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    targets = dict(defs)
    for stmt in tree.body:
        if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and isinstance(stmt.value, ast.Name) and stmt.value.id in defs):
            targets[stmt.targets[0].id] = defs[stmt.value.id]

    installed = {}
    for node in ast.walk(tree):
        name = fn = None
        if isinstance(node, ast.Call) and len(node.args) >= 3:
            f = node.func
            is_mp = (isinstance(f, ast.Attribute) and f.attr == "setattr"
                     and isinstance(f.value, ast.Name) and f.value.id == "monkeypatch")
            is_builtin = isinstance(f, ast.Name) and f.id == "setattr"
            key, value = node.args[1], node.args[2]
            if ((is_mp or is_builtin) and isinstance(key, ast.Constant)
                    and isinstance(key.value, str) and isinstance(value, ast.Name)):
                name, fn = key.value, value.id
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
            for t in node.targets:
                if isinstance(t, ast.Attribute) and t.attr in sigs:
                    name, fn = t.attr, node.value.id
        if name in sigs and fn in targets:
            d = targets[fn]
            installed[(name, id(d))] = (name, d.lineno, d.args)
    fakes.extend(installed.values())

    out = []
    for name, line, args in fakes:
        n, variadic = _fake_arity(args)
        options = sigs[name]
        if variadic or any(m == n for _, m in options):
            continue
        component_id, m = options[0]
        out.append(_finding(
            4, "fake_signature_mismatch", line,
            f"{name} takes {n} parameters; the interface of {component_id} gives {m}"))
    return out


# ---------------------------------------------------------------- stub run

def _load_run_environment():
    here = Path(__file__).resolve().parent
    gen_dir = next(d for d in [here, *here.parents] if d.name == "gen")
    path = gen_dir.parent / "gen" / "run-environment" / "run_environment.py"
    spec = importlib.util.spec_from_file_location("run_environment", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_environment"] = module
    spec.loader.exec_module(module)
    return module


def _stub_run(tmp, test_source, names, fixtures, timeout, interpreter, assets, drivers):
    target = tmp / _TEST_FILE
    target.write_text(test_source, encoding="utf-8")
    for name in names:
        (tmp / f"{name}.py").write_text(_STUB_SOURCE, encoding="utf-8")
    (tmp / "hotdocs_probe_assets.py").write_text(_PLUGIN_SOURCE, encoding="utf-8")
    if fixtures:
        pkg = tmp / "hotdocs_fixtures"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        for fname, text in fixtures.items():
            (pkg / f"{fname}.py").write_text(text, encoding="utf-8")

    run_env = _load_run_environment()
    box = run_env.containment()
    if not _get(box, "contained"):
        found = run_env.unsafe_signals([target.resolve()])
        if found:
            entries = []
            for text in found:
                line = int(re.search(r":(\d+): signals PID", text).group(1))
                entries.append(_finding(5, "unsafe_signal", line, text))
            return entries, 0, 0
    pre = _get(box, "prefix")
    prefix = list(pre() if callable(pre) else pre)

    report = tmp / "report.xml"
    cmd = prefix + [
        interpreter, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--noconftest",
        "-p", "hotdocs_probe_assets", f"--junitxml={report}", _TEST_FILE,
    ]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(tmp)
    if assets is not None:
        env["HOTDOCS_PROBE_ASSETS"] = json.dumps(assets)
    else:
        env.pop("HOTDOCS_PROBE_ASSETS", None)
    env["HOTDOCS_PROBE_DRIVERS"] = json.dumps(drivers or [])
    env["HOTDOCS_CONTAINED"] = "1"

    proc = subprocess.Popen(
        cmd, cwd=str(tmp), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, start_new_session=True,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return [_finding(5, "probe_timeout", None,
                         f"stub run exceeded {timeout} seconds")], 0, 0

    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    last_line = lines[-1] if lines else ""
    collection = [_finding(5, "collection_error", None, last_line)]
    if proc.returncode in (2, 3, 4):
        return collection, 0, 0

    elements = list(ET.parse(report).iter("testcase")) if report.exists() else []
    entries = []
    tests_run = 0
    tests_reached = 0
    collection_failed = not elements
    setup_reached = False
    for case in elements:
        children = [c for c in case if c.tag in ("failure", "error", "skipped")]
        bad = [c for c in children if c.tag in ("failure", "error")]
        if any(c.tag == "error" and c.get("message") == "collection failure" for c in bad):
            collection_failed = True
            continue
        tests_run += 1
        name = case.get("name", "")
        if not children:
            entries.append(_finding(
                5, "vacuous", None,
                f"{name} passed without reaching the code under test", severity="warn"))
            continue
        if not bad:
            continue
        child = bad[0]
        msg = child.get("message", "")
        if "HotdocsProbeUndeclaredAsset" in msg:
            entries.append(_finding(5, "test_bug", None, f"{name}: {msg}"))
        elif "HotdocsProbeStubReached" in msg:
            tests_reached += 1
            setup_reached = setup_reached or child.tag == "error"
        elif (child.tag == "error" and setup_reached
              and msg == 'failed on setup with "AssertionError"'):
            pass
        elif child.tag == "error" or msg.startswith(_BUG_PREFIXES):
            entries.append(_finding(5, "test_bug", None, f"{name}: {msg}"))

    if collection_failed:
        return collection, tests_run, tests_reached
    return entries, tests_run, tests_reached


# ---------------------------------------------------------------- probe

def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,
          interpreter=None, assets=None, drivers=None):
    try:
        tree = ast.parse(test_source)
    except SyntaxError as exc:
        return _report([_finding(1, "syntax_error", exc.lineno or 1,
                                 f"{type(exc).__name__}: {exc.msg}")], 0, 0)
    except (ValueError, RecursionError, MemoryError) as exc:
        return _report([_finding(1, "syntax_error", 1,
                                 f"{type(exc).__name__}: {exc}")], 0, 0)

    names = [module_name] if isinstance(module_name, str) else list(module_name)
    dependency_interfaces = _get(criterion_bundle, "dependency_interfaces") or {}
    fixtures = _get(criterion_bundle, "fixtures") or {}
    python = interpreter if interpreter is not None else sys.executable

    entries = []
    entries += _check_pyflakes(test_source)
    entries += _check_imports(tree, names, fixtures, interpreter)
    entries += _check_fakes(tree, dependency_interfaces)
    if any(f["severity"] == "error" for _, f in entries):
        return _report(entries, 0, 0)

    tmp = Path(tempfile.mkdtemp())
    try:
        run_entries, tests_run, tests_reached = _stub_run(
            tmp, test_source, names, fixtures, timeout, python, assets, drivers)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _report(entries + run_entries, tests_run, tests_reached)
