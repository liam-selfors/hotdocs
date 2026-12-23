"""Test probe: checks a generated test file for defects of its own."""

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
from collections.abc import Mapping
from dataclasses import dataclass, field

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

_ASSET_PLUGIN_SOURCE = '''import json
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
    "print(json.dumps([p for p in json.loads(sys.argv[1]) "
    "if importlib.util.find_spec(p) is None]))\n"
)

_IMPORT_GUARDS = ("ImportError", "ModuleNotFoundError")
_BUG_PREFIXES = ("NameError", "UnboundLocalError", "ImportError",
                 "ModuleNotFoundError")
_REACHED = "HotdocsProbeStubReached"
_UNDECLARED = "HotdocsProbeUndeclaredAsset"
_SETUP_ASSERTION = 'failed on setup with "AssertionError"'


@dataclass
class ProbeReport:
    ok: bool
    findings: list = field(default_factory=list)
    tests_run: int = 0
    tests_reached: int = 0

    def to_dict(self):
        return {
            "ok": self.ok,
            "findings": [dict(f) for f in self.findings],
            "tests_run": self.tests_run,
            "tests_reached": self.tests_reached,
        }


def _finding(kind, line, message, severity="error"):
    return {"kind": kind, "severity": severity, "line": line,
            "message": message}


def _sorted(findings):
    return sorted(findings, key=lambda f: (
        f["line"] is not None, f["line"] or 0, f["message"]))


def _read(obj, key):
    if isinstance(obj, Mapping):
        value = obj.get(key)
    else:
        value = getattr(obj, key, None)
    return value or {}


def _report(findings, tests_run=0, tests_reached=0):
    ok = not any(f["severity"] == "error" for f in findings)
    return ProbeReport(ok=ok, findings=findings, tests_run=tests_run,
                       tests_reached=tests_reached)


# --- R-PROBE-002: pyflakes -------------------------------------------------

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
    findings = []
    for m in reporter.messages:
        if isinstance(m, pyflakes.messages.UndefinedName):
            findings.append(_finding(
                "undefined_name", m.lineno,
                f"undefined name '{m.message_args[0]}'"))
    return _sorted(findings)


# --- R-PROBE-003: imports --------------------------------------------------

def _guards_import(handler_type):
    if handler_type is None:
        return False
    nodes = handler_type.elts if isinstance(handler_type, ast.Tuple) \
        else [handler_type]
    for n in nodes:
        name = n.id if isinstance(n, ast.Name) else getattr(n, "attr", None)
        if name in _IMPORT_GUARDS:
            return True
    return False


def _collect_imports(node, guarded, out):
    if isinstance(node, ast.Import):
        if not guarded:
            for alias in node.names:
                out.append((node.lineno, alias.name.split(".")[0]))
        return
    if isinstance(node, ast.ImportFrom):
        if not guarded and node.level == 0:
            out.append((node.lineno, node.module.split(".")[0]))
        return
    try_types = (ast.Try,) + ((ast.TryStar,) if hasattr(ast, "TryStar")
                              else ())
    if isinstance(node, try_types):
        body_guarded = guarded or any(
            _guards_import(h.type) for h in node.handlers)
        for child in node.body:
            _collect_imports(child, body_guarded, out)
        for child in node.handlers + node.orelse + node.finalbody:
            _collect_imports(child, guarded, out)
        return
    for child in ast.iter_child_nodes(node):
        _collect_imports(child, guarded, out)


def _check_imports(tree, names, fixtures, interpreter):
    imports = []
    _collect_imports(tree, False, imports)
    remaining = []
    for line, part in imports:
        if part in names or part in sys.stdlib_module_names:
            continue
        if part == "hotdocs_fixtures" and fixtures:
            continue
        remaining.append((line, part))
    if not remaining:
        return []
    parts = sorted({p for _, p in remaining})
    if interpreter is None:
        missing = {p for p in parts if importlib.util.find_spec(p) is None}
    else:
        proc = subprocess.run(
            [interpreter, "-c", _FIND_SPEC_SCRIPT, json.dumps(parts)],
            capture_output=True, text=True, env=dict(os.environ))
        missing = set(json.loads(proc.stdout))
    findings = [_finding("unknown_import", line, f"cannot import '{part}'")
                for line, part in remaining if part in missing]
    return _sorted(findings)


# --- R-PROBE-004: fake arity -----------------------------------------------

_SIG_NAME = re.compile(r"([A-Za-z_]\w*)\(")
_ARROW = re.compile(r"\s*->")


def _split_params(text):
    params = []
    depth = 0
    current = []
    for c in text:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            params.append("".join(current))
            current = []
        else:
            current.append(c)
    params.append("".join(current))
    return [p for p in (s.strip() for s in params)
            if p and p not in ("*", "self", "/")]


def _signatures(text):
    sigs = []
    for m in _SIG_NAME.finditer(text):
        start = m.end()
        depth = 0
        end = None
        for i in range(start, len(text)):
            c = text[i]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                if depth == 0:
                    if c == ")":
                        end = i
                    break
                depth -= 1
        if end is None or not _ARROW.match(text, end + 1):
            continue
        sigs.append((m.group(1), len(_split_params(text[start:end]))))
    return sigs


def _arity(fn):
    a = fn.args
    if a.vararg is not None or a.kwarg is not None:
        return None
    return len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs)


def _check_fake(name, fn, line, interfaces):
    entries = interfaces.get(name)
    if not entries:
        return None
    n = _arity(fn)
    if n is None or any(m == n for _, m in entries):
        return None
    cid, m = entries[0]
    return _finding(
        "fake_signature_mismatch", line,
        f"{name} takes {n} parameters; the interface of {cid} gives {m}")


def _check_fakes(tree, dependency_interfaces):
    interfaces = {}
    for cid, text in dependency_interfaces.items():
        for name, count in _signatures(text):
            interfaces.setdefault(name, []).append((cid, count))
    if not interfaces:
        return []
    func_types = (ast.FunctionDef, ast.AsyncFunctionDef)
    findings = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                sub = ast.parse(node.value)
            except Exception:
                continue
            for d in sub.body:
                if isinstance(d, func_types):
                    f = _check_fake(d.name, d, node.lineno + d.lineno - 1,
                                    interfaces)
                    if f is not None:
                        findings.append(f)

    top = {d.name: d for d in tree.body if isinstance(d, func_types)}
    alias = {}
    for stmt in tree.body:
        if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and isinstance(stmt.value, ast.Name)):
            alias[stmt.targets[0].id] = stmt.value.id

    def resolve(name):
        return top.get(name) or top.get(alias.get(name))

    installed = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            is_setattr = (isinstance(func, ast.Name) and func.id == "setattr") \
                or (isinstance(func, ast.Attribute) and func.attr == "setattr")
            if (is_setattr and len(node.args) >= 3
                    and isinstance(node.args[1], ast.Constant)
                    and isinstance(node.args[1].value, str)
                    and isinstance(node.args[2], ast.Name)):
                installed.append((node.args[1].value, node.args[2].id))
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Name):
            for target in node.targets:
                if isinstance(target, ast.Attribute):
                    installed.append((target.attr, node.value.id))

    seen = set()
    for name, fn_name in installed:
        fn = resolve(fn_name)
        if fn is None or (name, id(fn)) in seen:
            continue
        seen.add((name, id(fn)))
        f = _check_fake(name, fn, fn.lineno, interfaces)
        if f is not None:
            findings.append(f)
    return _sorted(findings)


# --- R-PROBE-005: stub run -------------------------------------------------

def _last_line(proc):
    for text in (proc.stdout or "", proc.stderr or ""):
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if lines:
            return lines[-1]
    return ""


def _stub_run(test_source, names, fixtures, interpreter, timeout, assets,
              drivers):
    tmp = tempfile.mkdtemp()
    try:
        with open(os.path.join(tmp, _TEST_FILE), "w", encoding="utf-8") as fh:
            fh.write(test_source)
        for name in names:
            with open(os.path.join(tmp, name + ".py"), "w",
                      encoding="utf-8") as fh:
                fh.write(_STUB_SOURCE)
        with open(os.path.join(tmp, "hotdocs_probe_assets.py"), "w",
                  encoding="utf-8") as fh:
            fh.write(_ASSET_PLUGIN_SOURCE)
        if fixtures:
            pkg = os.path.join(tmp, "hotdocs_fixtures")
            os.mkdir(pkg)
            with open(os.path.join(pkg, "__init__.py"), "w",
                      encoding="utf-8") as fh:
                fh.write("")
            for fname, text in fixtures.items():
                with open(os.path.join(pkg, fname + ".py"), "w",
                          encoding="utf-8") as fh:
                    fh.write(text)

        env = dict(os.environ)
        env["PYTHONPATH"] = tmp
        if assets is not None:
            env["HOTDOCS_PROBE_ASSETS"] = json.dumps(assets)
        else:
            env.pop("HOTDOCS_PROBE_ASSETS", None)
        env["HOTDOCS_PROBE_DRIVERS"] = json.dumps(drivers or [])

        report_path = os.path.join(tmp, "report.xml")
        cmd = [interpreter, "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "--noconftest", "-p", "hotdocs_probe_assets",
               f"--junitxml={report_path}", _TEST_FILE]
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True,
                                  text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return [_finding("probe_timeout", None,
                             f"stub run exceeded {timeout} seconds")], 0, 0

        cases = []
        if os.path.exists(report_path):
            cases = list(ET.parse(report_path).getroot().iter("testcase"))
        collection_record = False
        real = []
        for tc in cases:
            if any(c.tag == "error" and c.get("message") == "collection failure"
                   for c in tc):
                collection_record = True
            else:
                real.append(tc)
        if collection_record or not real or proc.returncode in (2, 3, 4):
            return [_finding("collection_error", None, _last_line(proc))], 0, 0

        findings = []
        reached_count = 0
        setup_reached = False
        for tc in real:
            name = tc.get("name")
            bad = [c for c in tc if c.tag in ("failure", "error")]
            if not bad:
                if not any(c.tag == "skipped" for c in tc):
                    findings.append(_finding(
                        "vacuous", None,
                        f"{name} passed without reaching the code under test",
                        severity="warn"))
                continue
            undeclared = [c for c in bad if _UNDECLARED in (c.get("message") or "")]
            if undeclared:
                findings.append(_finding(
                    "test_bug", None,
                    f"{name}: {undeclared[0].get('message')}"))
                continue
            reached = [c for c in bad if _REACHED in (c.get("message") or "")]
            if reached:
                reached_count += 1
                if any(c.tag == "error" for c in reached):
                    setup_reached = True
                continue
            if setup_reached and any(
                    c.tag == "error" and c.get("message") == _SETUP_ASSERTION
                    for c in bad):
                continue
            for c in bad:
                message = c.get("message") or ""
                if c.tag == "error" or message.startswith(_BUG_PREFIXES):
                    findings.append(_finding("test_bug", None,
                                             f"{name}: {message}"))
                    break
        return _sorted(findings), len(real), reached_count
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- probe -----------------------------------------------------------------

def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,
          interpreter=None, assets=None, drivers=None):
    names = [module_name] if isinstance(module_name, str) else list(module_name)

    try:
        tree = ast.parse(test_source)
    except SyntaxError as e:
        return _report([_finding("syntax_error", e.lineno or 1, str(e.msg))])
    except Exception as e:
        return _report([_finding("syntax_error", 1,
                                 f"{type(e).__name__}: {e}")])

    dependency_interfaces = _read(criterion_bundle, "dependency_interfaces")
    fixtures = _read(criterion_bundle, "fixtures")

    findings = []
    findings += _check_pyflakes(test_source)
    findings += _check_imports(tree, names, fixtures, interpreter)
    findings += _check_fakes(tree, dependency_interfaces)
    if any(f["severity"] == "error" for f in findings):
        return _report(findings)

    run_findings, tests_run, tests_reached = _stub_run(
        test_source, names, fixtures, interpreter or sys.executable, timeout,
        assets, drivers)
    return _report(findings + run_findings, tests_run, tests_reached)
