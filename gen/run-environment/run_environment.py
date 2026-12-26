"""Provision what a component's or capability's tests need before they run."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

_PROFILE = (
    "(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
    '(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
)
_WRITES_BEFORE = '(deny file-write*)(allow file-write* (subpath "'
_WRITES_AFTER = (
    '") (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper")'
    ' (regex #"^/dev/fd/") (regex #"^/dev/ttys"))'
)

_SIGNAL_FUNCS = {("os", "kill"), ("os", "killpg"), ("signal", "pthread_kill")}
_SIGNAL_METHODS = {"kill", "terminate", "send_signal"}

_FIXTURE_MARK = "HOTDOCS_FIXTURE_ERROR "

_IMPORT_SCRIPT = """import importlib
import json
import sys

for name in sys.argv[1:]:
    try:
        importlib.import_module("hotdocs_fixtures." + name)
    except BaseException as exc:
        print()
        print("HOTDOCS_FIXTURE_ERROR " + json.dumps([name, type(exc).__name__, str(exc)]))
        break
"""

_PLUGIN = '''"""pytest plugin written by hotdocs run-environment."""

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


def _load(adapter):
    name = Path(adapter).stem
    spec = importlib.util.spec_from_file_location(name, adapter)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def asset_runner():
    entries = json.loads(os.environ.get("HOTDOCS_ASSETS", "[]"))

    def run(path):
        for entry in entries:
            if entry["path"] == path:
                module = _load(entry["adapter"])
                return module.asset_runner(Path(entry["file"]))
        declared = ", ".join(entry["path"] for entry in entries) or "none"
        raise KeyError(
            "asset_runner: %r is not a declared asset (declared: %s)" % (path, declared)
        )

    return run


def _copy_screenshots(request, tmp_path):
    target = os.environ.get("HOTDOCS_SCREENSHOTS")
    if not target:
        return
    try:
        dest = Path(target) / Path(str(request.path)).stem
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True, exist_ok=True)
    except Exception:
        return
    for png in sorted((tmp_path / "screenshots").glob("*.png")):
        try:
            shutil.copyfile(png, dest / png.name)
        except Exception:
            pass


def _driver_fixture(entry):
    def session_fixture(request, tmp_path):
        module = _load(entry["adapter"])
        session = module.open_session(Path(entry["repo_root"]), tmp_path)
        try:
            yield session
        finally:
            session.close()
        _copy_screenshots(request, tmp_path)

    return pytest.fixture(name=entry["fixture"])(session_fixture)


for _entry in json.loads(os.environ.get("HOTDOCS_DRIVERS", "[]")):
    globals()["hotdocs_driver_" + _entry["fixture"]] = _driver_fixture(_entry)
'''


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root() -> Path:
    here = Path(os.path.abspath(__file__))
    return next(p.parent for p in here.parents if p.name == "gen")


def _hash(path):
    if path is None or not path.is_file():
        return None
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _frontmatter(path: Path) -> list[str]:
    if not path.is_file():
        return []
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip() == "---":
            break
        lines.append(line)
    return lines


def _items(lines: list[str], key: str) -> list[str]:
    for line in lines:
        if line.startswith(key + ":"):
            inner = line.partition("[")[2].partition("]")[0]
            return [item.strip() for item in inner.split(",") if item.strip()]
    return []


def _find(repo_root: Path, prefix: str, name: str):
    rel = Path("gen") / f"{prefix}-{name}" / f"{prefix}_{name.replace('-', '_')}.py"
    for base in (repo_root, _tool_root()):
        candidate = base / rel
        if candidate.exists():
            return candidate
    return None


def _load(path: Path):
    name = path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _provision(key, adapter, unknown, repo_root, reports, modules):
    name = key[1]
    if adapter is None:
        return False, unknown + name
    try:
        module = _load(adapter)
        report = module.provision(repo_root)
    except Exception as exc:
        return False, f"{name} adapter failed: {type(exc).__name__}: {exc}"
    reports[key] = report
    modules[key] = module
    if not _get(report, "ok"):
        return False, _get(report, "reason")
    return True, None


def _entry(head: dict, definition: Path, adapter, report) -> dict:
    entry = dict(head)
    entry["definition_sha256"] = _hash(definition)
    entry["adapter_sha256"] = _hash(adapter)
    entry["versions"] = {} if report is None else _get(report, "versions")
    entry["lockfile_sha256"] = None if report is None else _get(report, "lockfile_sha256")
    return entry


def _import_fixtures(interpreter, plugin_dir: str, fixtures: list[Path], rel: str):
    package = Path(plugin_dir) / "hotdocs_fixtures"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    for fixture in fixtures:
        shutil.copyfile(fixture, package / fixture.name)
    env = dict(os.environ)
    env["PYTHONPATH"] = plugin_dir
    proc = subprocess.run(
        [interpreter, "-B", "-c", _IMPORT_SCRIPT, *[f.stem for f in fixtures]],
        cwd=plugin_dir,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
    )
    for line in proc.stdout.splitlines():
        if line.startswith(_FIXTURE_MARK):
            name, kind, message = json.loads(line[len(_FIXTURE_MARK):])
            return f"fixture {rel}/{name}.py failed to import: {kind}: {message}"
    return None


@dataclass
class RunEnvironment:
    ok: bool
    failure_message: str | None
    interpreter: str | None
    assets: list
    drivers: list
    plugin_dir: str | None
    _asset_env: list = field(default_factory=list, repr=False)
    _driver_env: list = field(default_factory=list, repr=False)
    _screenshots: tuple | None = field(default=None, repr=False)

    def pytest_args(self) -> list[str]:
        return ["-p", "hotdocs_run_plugins"]

    def driver_fixtures(self) -> list[str]:
        return [entry["fixture"] for entry in self._driver_env]

    def env_for(self, code_dir: Path) -> dict[str, str]:
        code_dir = Path(code_dir)
        env = {
            "HOTDOCS_ASSETS": json.dumps(
                [
                    {"path": path, "file": os.path.abspath(code_dir / path), "adapter": adapter}
                    for path, adapter in self._asset_env
                ]
            ),
            "HOTDOCS_DRIVERS": json.dumps(self._driver_env),
        }
        if self._screenshots is not None and code_dir.resolve() == self._screenshots[0]:
            env["HOTDOCS_SCREENSHOTS"] = self._screenshots[1]
        return env

    def close(self) -> None:
        if self.plugin_dir is not None:
            shutil.rmtree(self.plugin_dir, ignore_errors=True)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "failure_message": self.failure_message,
            "interpreter": self.interpreter,
            "assets": self.assets,
            "drivers": self.drivers,
            "plugin_dir": self.plugin_dir,
        }


def _prepare(repo_root: Path, assets, drivers, fixture_rel, screenshots) -> RunEnvironment:
    kinds = ["python"]
    for kind, _path in assets:
        if kind not in kinds:
            kinds.append(kind)
    kind_adapters = {kind: _find(repo_root, "kind", kind) for kind in kinds}
    driver_adapters = {name: _find(repo_root, "driver", name) for name in drivers}

    steps = [(("kind", k), kind_adapters[k], "unknown asset kind: ") for k in kinds]
    steps += [(("driver", n), driver_adapters[n], "unknown test driver: ") for n in drivers]
    reports: dict = {}
    modules: dict = {}
    ok, failure = True, None
    for key, adapter, unknown in steps:
        ok, failure = _provision(key, adapter, unknown, repo_root, reports, modules)
        if not ok:
            break

    architecture = repo_root / "specs" / "architecture"
    asset_entries = [
        _entry(
            {"kind": kind, "path": path},
            architecture / f"asset-kind-{kind}.md",
            kind_adapters[kind],
            reports.get(("kind", kind)),
        )
        for kind, path in [("python", "."), *assets]
    ]
    driver_entries = [
        _entry(
            {"name": name},
            architecture / f"test-driver-{name}.md",
            driver_adapters[name],
            reports.get(("driver", name)),
        )
        for name in drivers
    ]

    def fail(message):
        return RunEnvironment(False, message, None, asset_entries, driver_entries, None)

    if not ok:
        return fail(failure)

    interpreter = _get(reports[("kind", "python")], "interpreter")

    fixtures = []
    if fixture_rel is not None:
        fixtures = sorted((repo_root / fixture_rel).glob("*.py"), key=lambda p: p.name)
    for fixture in fixtures:
        if not fixture.stem.isidentifier():
            return fail(f"fixture {fixture_rel}/{fixture.name}: name is not an identifier")

    plugin_dir = tempfile.mkdtemp()
    (Path(plugin_dir) / "hotdocs_run_plugins.py").write_text(_PLUGIN, encoding="utf-8")
    if fixtures:
        failure = _import_fixtures(interpreter, plugin_dir, fixtures, fixture_rel)
        if failure is not None:
            shutil.rmtree(plugin_dir, ignore_errors=True)
            return fail(failure)

    asset_env = [(path, str(kind_adapters[kind])) for kind, path in assets]
    driver_env = [
        {
            "name": name,
            "fixture": modules[("driver", name)].FIXTURE,
            "adapter": str(driver_adapters[name]),
            "repo_root": str(repo_root),
        }
        for name in drivers
    ]
    return RunEnvironment(
        True,
        None,
        interpreter,
        asset_entries,
        driver_entries,
        plugin_dir,
        asset_env,
        driver_env,
        screenshots,
    )


def prepare(component_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(os.path.abspath(repo_root))
    slug = component_id.removeprefix("comp-")
    lines = _frontmatter(repo_root / "specs" / "components" / slug / "component.md")
    assets = [tuple(item.partition(":")[::2]) for item in _items(lines, "assets")]
    drivers = sorted(_items(lines, "drivers"))
    screenshots = (
        (repo_root / "gen" / slug).resolve(),
        str(repo_root / ".hotdocs" / "screenshots" / slug),
    )
    return _prepare(
        repo_root,
        assets,
        drivers,
        f"specs/components/{slug}/acceptance/fixtures",
        screenshots,
    )


def prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(os.path.abspath(repo_root))
    drivers: list[str] = []
    for doc in sorted((repo_root / "specs" / "product").glob("*.md")):
        lines = _frontmatter(doc)
        ids = [line.partition(":")[2].strip() for line in lines if line.startswith("id:")]
        if capability_id in ids:
            drivers = sorted(_items(lines, "drivers"))
            break
    return _prepare(repo_root, [], drivers, None, None)


@dataclass
class Containment:
    contained: bool
    note: str
    tool: str | None
    _prefix: list = field(default_factory=list, repr=False)

    def prefix(self, writable: Path | None = None) -> list[str]:
        if writable is not None and self.tool == "sandbox-exec":
            profile = _PROFILE + _WRITES_BEFORE + os.path.realpath(writable) + _WRITES_AFTER
            return self._prefix[:2] + [profile]
        return list(self._prefix)

    def to_dict(self) -> dict:
        return {"contained": self.contained, "note": self.note, "tool": self.tool}


def _candidates():
    if sys.platform == "darwin":
        return [("sandbox-exec", ["-p", _PROFILE], "/usr/bin/true")]
    if sys.platform.startswith("linux"):
        return [
            (
                "unshare",
                ["--user", "--map-current-user", "--pid", "--fork", "--mount", "--mount-proc"],
                "/bin/true",
            ),
            (
                "bwrap",
                ["--unshare-pid", "--die-with-parent", "--dev-bind", "/", "/", "--proc", "/proc"],
                "/bin/true",
            ),
        ]
    return []


def containment() -> Containment:
    if os.environ.get("HOTDOCS_CONTAINED") == "1":
        return Containment(True, "contained by the caller", None)
    reasons = []
    for tool, args, probe in _candidates():
        path = shutil.which(tool)
        if path is None:
            reasons.append(f"{tool} not found")
            continue
        try:
            proc = subprocess.run(
                [path, *args, probe],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=10,
            )
            if proc.returncode == 0:
                return Containment(True, f"contained by {tool}", tool, [path, *args])
            output = proc.stderr + proc.stdout
        except (OSError, subprocess.TimeoutExpired) as exc:
            output = str(exc)
        reasons.append(f"{tool} refused: {(output.splitlines() or [''])[0].strip()}")
    why = "; ".join(reasons)
    if "bwrap not found" in reasons:
        why += "; installing bubblewrap (bwrap) may allow containment"
    note = f"not contained: {why}"
    sys.stderr.write(f"hotdocs: warning: test runs are {note}\n")
    return Containment(False, note, None)


def _parse(path):
    try:
        return ast.parse(Path(path).read_bytes())
    except (OSError, SyntaxError, ValueError):
        return None


def _imports(tree) -> dict:
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("os", "signal", "subprocess"):
            for alias in node.names:
                names[alias.asname or alias.name] = (node.module, alias.name)
    return names


def _qualified(func, imports):
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return (func.value.id, func.attr)
    if isinstance(func, ast.Name):
        return imports.get(func.id)
    return None


def _unsafe_pid(arg) -> bool:
    if isinstance(arg, ast.UnaryOp):
        return isinstance(arg.op, ast.USub)
    return isinstance(arg, ast.Constant) and isinstance(arg.value, int) and arg.value <= 0


def unsafe_signals(paths: list[Path]) -> list[str]:
    findings = []
    for path in paths:
        if Path(path).suffix != ".py":
            continue
        tree = _parse(path)
        if tree is None:
            continue
        imports = _imports(tree)
        found = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and node.args
                and _qualified(node.func, imports) in _SIGNAL_FUNCS
                and _unsafe_pid(node.args[0])
            ):
                text = f"{path}:{node.lineno}: signals PID {ast.unparse(node.args[0])}"
                found.append((node.lineno, node.col_offset, text))
        findings.extend(text for _line, _col, text in sorted(found))
    return findings


def _kill_command(call) -> bool:
    if not call.args or not isinstance(call.args[0], (ast.List, ast.Tuple)):
        return False
    elts = call.args[0].elts
    return bool(elts) and isinstance(elts[0], ast.Constant) and elts[0].value in ("kill", "pkill")


def _sends(call, imports) -> bool:
    qualified = _qualified(call.func, imports)
    if qualified in _SIGNAL_FUNCS:
        return True
    if isinstance(call.func, ast.Attribute) and call.func.attr in _SIGNAL_METHODS:
        return True
    return qualified is not None and qualified[0] == "subprocess" and _kill_command(call)


def signalling_lines(path: Path) -> set[int]:
    tree = _parse(path)
    if tree is None:
        return set()
    imports = _imports(tree)
    functions = [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    calls = {f: [n for n in ast.walk(f) if isinstance(n, ast.Call)] for f in functions}
    signalling = {f for f in functions if any(_sends(c, imports) for c in calls[f])}
    while True:
        names = {f.name for f in signalling}
        more = {
            f
            for f in functions
            if f not in signalling
            and any(isinstance(c.func, ast.Name) and c.func.id in names for c in calls[f])
        }
        if not more:
            break
        signalling |= more
    return {line for f in signalling for line in range(f.lineno, f.end_lineno + 1)}
