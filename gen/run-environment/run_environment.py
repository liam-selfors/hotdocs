"""Provision what a component's or capability's tests need, and write the
pytest plugin that gives each run `asset_runner` and each driver's fixture."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

_PLUGIN_NAME = "hotdocs_run_plugins"

_PLUGIN = '''"""hotdocs run plugin: the asset_runner fixture and each driver's fixture."""

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


def _load(adapter):
    name = "hotdocs_adapter_" + Path(adapter).stem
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
                return _load(entry["adapter"]).asset_runner(Path(entry["file"]))
        declared = ", ".join(entry["path"] for entry in entries) or "none"
        raise KeyError(
            "asset_runner: " + repr(path) + " is not a declared asset (declared: " + declared + ")"
        )

    return run


def _keep_screenshots(request, tmp_path):
    target = os.environ.get("HOTDOCS_SCREENSHOTS")
    if not target:
        return
    try:
        stem_dir = Path(target) / Path(str(request.path)).stem
        if stem_dir.exists():
            shutil.rmtree(stem_dir)
        for png in sorted((tmp_path / "screenshots").glob("*.png")):
            try:
                stem_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(png, stem_dir / png.name)
            except Exception:
                pass
    except Exception:
        pass


def _driver_fixture(entry):
    @pytest.fixture(name=entry["fixture"])
    def fixture(request, tmp_path):
        session = _load(entry["adapter"]).open_session(Path(entry["repo_root"]), tmp_path)
        try:
            yield session
        finally:
            session.close()
            _keep_screenshots(request, tmp_path)

    return fixture


for _index, _entry in enumerate(json.loads(os.environ.get("HOTDOCS_DRIVERS", "[]"))):
    globals()["hotdocs_driver_fixture_" + str(_index)] = _driver_fixture(_entry)
'''

_IMPORT_MARK = "HOTDOCS-FIXTURE-IMPORT-FAILED:"

_IMPORT_SCRIPT = (
    "import importlib, json, sys\n"
    "for name in json.loads(sys.argv[1]):\n"
    "    try:\n"
    "        importlib.import_module('hotdocs_fixtures.' + name)\n"
    "    except BaseException as exc:\n"
    "        sys.stdout.write('\\n' + " + repr(_IMPORT_MARK) + " + json.dumps([name, type(exc).__name__, str(exc)]) + '\\n')\n"
    "        break\n"
)

_PROFILE = (
    '(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))'
    '(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
)

_WRITES = (
    '(deny file-write*)(allow file-write* (subpath "{}") (literal "/dev/null") '
    '(literal "/dev/tty") (literal "/dev/dtracehelper") (regex #"^/dev/fd/") '
    '(regex #"^/dev/ttys"))'
)

_LINUX_ARGS = {
    "unshare": ["--user", "--map-current-user", "--pid", "--fork", "--mount", "--mount-proc"],
    "bwrap": ["--unshare-pid", "--die-with-parent", "--dev-bind", "/", "/", "--proc", "/proc"],
}

_SIGNAL_FUNCS = {"os": {"kill", "killpg"}, "signal": {"pthread_kill"}}
_SIGNAL_METHODS = {"kill", "terminate", "send_signal"}


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parent)


def _sha(path):
    if path is None or not Path(path).is_file():
        return None
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _lookup(repo_root: Path, prefix: str, name: str):
    module = prefix + "_" + name.replace("-", "_") + ".py"
    for root in (repo_root, _tool_root()):
        path = root / "gen" / (prefix + "-" + name) / module
        if path.is_file():
            return Path(os.path.abspath(path))
    return None


def _load(path: Path):
    name = path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        sys.modules[name] = module
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _frontmatter(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    lines = []
    for line in text.splitlines()[1:]:
        if line.strip() == "---":
            break
        lines.append(line)
    return lines


def _list_line(lines: list[str], key: str) -> list[str]:
    for line in lines:
        if line.startswith(key + ":"):
            inner = line[line.find("[") + 1:line.find("]")]
            return [item.strip() for item in inner.split(",") if item.strip()]
    return []


def _provision(repo_root, name, path, unknown, reports, fixtures):
    """Provision one adapter; return the failure message, or None."""
    if path is None:
        return unknown + ": " + name
    try:
        module = _load(path)
        report = module.provision(repo_root)
        if fixtures is not None:
            fixtures[name] = module.FIXTURE
    except Exception as exc:
        return f"{name} adapter failed: {type(exc).__name__}: {exc}"
    reports[name] = report
    if _get(report, "ok"):
        return None
    return str(_get(report, "reason"))


@dataclass
class RunEnvironment:
    ok: bool
    failure_message: str | None
    interpreter: str | None
    assets: list
    drivers: list
    plugin_dir: str | None
    _asset_env: list = field(default_factory=list, repr=False, compare=False)
    _driver_env: list = field(default_factory=list, repr=False, compare=False)
    _fixtures: list = field(default_factory=list, repr=False, compare=False)
    _screenshots: tuple | None = field(default=None, repr=False, compare=False)

    def pytest_args(self) -> list[str]:
        return ["-p", _PLUGIN_NAME]

    def driver_fixtures(self) -> list[str]:
        return list(self._fixtures)

    def env_for(self, code_dir: Path) -> dict[str, str]:
        code_dir = Path(code_dir)
        env = {
            "HOTDOCS_ASSETS": json.dumps([
                {"path": entry["path"],
                 "file": os.path.abspath(code_dir / entry["path"]),
                 "adapter": entry["adapter"]}
                for entry in self._asset_env
            ]),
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


def _fixture_failure(repo_root: Path, slug: str, interpreter, plugin_dir: str, files: list[Path]):
    package = Path(plugin_dir) / "hotdocs_fixtures"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    for file in files:
        (package / file.name).write_bytes(file.read_bytes())
    proc = subprocess.run(
        [str(interpreter), "-B", "-c", _IMPORT_SCRIPT, json.dumps([f.stem for f in files])],
        capture_output=True, text=True, errors="replace", cwd=plugin_dir,
        env=dict(os.environ, PYTHONPATH=plugin_dir),
    )
    for line in proc.stdout.splitlines():
        if line.startswith(_IMPORT_MARK):
            name, exc_type, message = json.loads(line[len(_IMPORT_MARK):])
            return (f"fixture specs/components/{slug}/acceptance/fixtures/{name}.py "
                    f"failed to import: {exc_type}: {message}")
    return None


def _prepare(repo_root: Path, slug, assets: list, drivers: list) -> RunEnvironment:
    kinds = list(dict.fromkeys(["python"] + [kind for kind, _ in assets]))
    kind_paths = {kind: _lookup(repo_root, "kind", kind) for kind in kinds}
    names = sorted(set(drivers))
    driver_paths = {name: _lookup(repo_root, "driver", name) for name in names}
    kind_reports: dict = {}
    driver_reports: dict = {}
    fixtures: dict = {}

    failure = None
    for kind in kinds:
        failure = _provision(repo_root, kind, kind_paths[kind], "unknown asset kind",
                             kind_reports, None)
        if failure is not None:
            break
    if failure is None:
        for name in names:
            failure = _provision(repo_root, name, driver_paths[name], "unknown test driver",
                                 driver_reports, fixtures)
            if failure is not None:
                break

    architecture = repo_root / "specs" / "architecture"
    asset_entries = []
    for kind, path in [("python", ".")] + assets:
        report = kind_reports.get(kind)
        asset_entries.append({
            "kind": kind,
            "path": path,
            "definition_sha256": _sha(architecture / f"asset-kind-{kind}.md"),
            "adapter_sha256": _sha(kind_paths[kind]),
            "versions": dict(_get(report, "versions") or {}),
            "lockfile_sha256": _get(report, "lockfile_sha256"),
        })
    driver_entries = []
    for name in names:
        report = driver_reports.get(name)
        driver_entries.append({
            "name": name,
            "definition_sha256": _sha(architecture / f"test-driver-{name}.md"),
            "adapter_sha256": _sha(driver_paths[name]),
            "versions": dict(_get(report, "versions") or {}),
            "lockfile_sha256": _get(report, "lockfile_sha256"),
        })

    def failed(message):
        return RunEnvironment(False, message, None, asset_entries, driver_entries, None)

    if failure is not None:
        return failed(failure)

    interpreter = _get(kind_reports["python"], "interpreter")

    files = []
    if slug is not None:
        fixtures_dir = repo_root / "specs" / "components" / slug / "acceptance" / "fixtures"
        files = sorted((p for p in fixtures_dir.glob("*.py") if p.is_file()), key=lambda p: p.name)
        for file in files:
            if not file.stem.isidentifier():
                return failed(f"fixture specs/components/{slug}/acceptance/fixtures/{file.stem}.py: "
                              "name is not an identifier")

    plugin_dir = tempfile.mkdtemp()
    (Path(plugin_dir) / (_PLUGIN_NAME + ".py")).write_text(_PLUGIN, encoding="utf-8")
    if files:
        failure = _fixture_failure(repo_root, slug, interpreter, plugin_dir, files)
        if failure is not None:
            shutil.rmtree(plugin_dir, ignore_errors=True)
            return failed(failure)

    screenshots = None
    if slug is not None:
        screenshots = ((repo_root / "gen" / slug).resolve(),
                       str(repo_root / ".hotdocs" / "screenshots" / slug))
    return RunEnvironment(
        True, None, interpreter, asset_entries, driver_entries, plugin_dir,
        _asset_env=[{"path": path, "adapter": str(kind_paths[kind])} for kind, path in assets],
        _driver_env=[{"name": name, "fixture": fixtures[name],
                      "adapter": str(driver_paths[name]), "repo_root": str(repo_root)}
                     for name in names],
        _fixtures=[fixtures[name] for name in names],
        _screenshots=screenshots,
    )


def prepare(component_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(os.path.abspath(repo_root))
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    lines = _frontmatter(repo_root / "specs" / "components" / slug / "component.md")
    assets = []
    for item in _list_line(lines, "assets"):
        kind, _, path = item.partition(":")
        assets.append((kind, path))
    return _prepare(repo_root, slug, assets, _list_line(lines, "drivers"))


def prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(os.path.abspath(repo_root))
    drivers: list = []
    for md in sorted((repo_root / "specs" / "product").glob("*.md")):
        lines = _frontmatter(md)
        ids = [line[len("id:"):].strip() for line in lines if line.startswith("id:")]
        if capability_id in ids:
            drivers = _list_line(lines, "drivers")
            break
    return _prepare(repo_root, None, [], drivers)


@dataclass
class Containment:
    contained: bool
    note: str
    tool: str | None
    _path: str | None = field(default=None, repr=False, compare=False)

    def prefix(self, writable: Path | None = None) -> list[str]:
        if self.tool is None:
            return []
        if self.tool == "sandbox-exec":
            profile = _PROFILE
            if writable is not None:
                profile = _PROFILE + _WRITES.format(os.path.realpath(writable))
            return [self._path, "-p", profile]
        return [self._path, *_LINUX_ARGS[self.tool]]

    def to_dict(self) -> dict:
        return {"contained": self.contained, "note": self.note, "tool": self.tool}


def containment() -> Containment:
    if os.environ.get("HOTDOCS_CONTAINED") == "1":
        return Containment(True, "contained by the caller", None)
    if sys.platform == "darwin":
        tools = ["sandbox-exec"]
    elif sys.platform.startswith("linux"):
        tools = ["unshare", "bwrap"]
    else:
        tools = []
    reasons = []
    for tool in tools:
        path = shutil.which(tool)
        if path is None:
            reasons.append(f"{tool} not found")
            continue
        if tool == "sandbox-exec":
            command = [path, "-p", _PROFILE, "/usr/bin/true"]
        else:
            command = [path, *_LINUX_ARGS[tool], "/bin/true"]
        try:
            proc = subprocess.run(command, capture_output=True, timeout=10)
            code, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            code, out, err = None, exc.stdout or b"", exc.stderr or b""
        except OSError as exc:
            code, out, err = None, b"", str(exc).encode()
        if code == 0:
            return Containment(True, f"contained by {tool}", tool, path)
        text = (err + out).decode(errors="replace").strip()
        reasons.append(f"{tool} refused: {(text.splitlines() or [''])[0].strip()}")
    why = "; ".join(reasons)
    if "bwrap not found" in reasons:
        why += "; installing bubblewrap (bwrap) may allow containment"
    note = f"not contained: {why}"
    sys.stderr.write(f"hotdocs: warning: test runs are {note}\n")
    return Containment(False, note, None)


def _parse(path: Path):
    try:
        return ast.parse(Path(path).read_bytes())
    except (OSError, SyntaxError, ValueError):
        return None


def _imported(tree, module_names: dict) -> set:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in module_names:
            for alias in node.names:
                if module_names[node.module] is None or alias.name in module_names[node.module]:
                    names.add(alias.asname or alias.name)
    return names


def _is_signal_call(call: ast.Call, names: set) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return func.attr in _SIGNAL_FUNCS.get(func.value.id, ())
    return isinstance(func, ast.Name) and func.id in names


def _literal_pid(arg) -> bool:
    if isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub):
        return True
    return isinstance(arg, ast.Constant) and isinstance(arg.value, int) and arg.value <= 0


def unsafe_signals(paths: list[Path]) -> list[str]:
    findings: list[str] = []
    for path in paths:
        if Path(path).suffix != ".py":
            continue
        tree = _parse(path)
        if tree is None:
            continue
        names = _imported(tree, _SIGNAL_FUNCS)
        calls = sorted(
            (node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and _is_signal_call(node, names)
             and node.args and _literal_pid(node.args[0])),
            key=lambda node: (node.lineno, node.col_offset),
        )
        findings += [f"{path}:{node.lineno}: signals PID {ast.unparse(node.args[0])}"
                     for node in calls]
    return findings


def signalling_lines(path: Path) -> set[int]:
    tree = _parse(path)
    if tree is None:
        return set()
    names = _imported(tree, _SIGNAL_FUNCS)
    subprocess_names = _imported(tree, {"subprocess": None})

    def is_subprocess(func) -> bool:
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            return func.value.id == "subprocess"
        return isinstance(func, ast.Name) and func.id in subprocess_names

    def sends(call: ast.Call) -> bool:
        if _is_signal_call(call, names):
            return True
        if isinstance(call.func, ast.Attribute) and call.func.attr in _SIGNAL_METHODS:
            return True
        if is_subprocess(call.func) and call.args:
            first = call.args[0]
            return (isinstance(first, (ast.List, ast.Tuple)) and bool(first.elts)
                    and isinstance(first.elts[0], ast.Constant)
                    and first.elts[0].value in ("kill", "pkill"))
        return False

    functions = [node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    calls = {fn: [c for c in ast.walk(fn) if isinstance(c, ast.Call)] for fn in functions}
    signalling = {fn for fn in functions if any(sends(c) for c in calls[fn])}
    while True:
        signalling_names = {fn.name for fn in signalling}
        new = {fn for fn in functions if fn not in signalling
               and any(isinstance(c.func, ast.Name) and c.func.id in signalling_names
                       for c in calls[fn])}
        if not new:
            break
        signalling |= new
    lines: set[int] = set()
    for fn in signalling:
        lines.update(range(fn.lineno, fn.end_lineno + 1))
    return lines


def _proc_pids():
    try:
        return [int(name) for name in os.listdir("/proc") if name.isdigit()]
    except OSError:
        return None


def _ps(args: list[str]):
    try:
        return subprocess.run(["/bin/ps", *args], capture_output=True, text=True,
                              errors="replace").stdout
    except (OSError, subprocess.SubprocessError):
        return None


def _parents():
    """pid -> parent pid for every process, or None when it cannot be read."""
    table = {}
    if sys.platform.startswith("linux"):
        pids = _proc_pids()
        if pids is None:
            return None
        for pid in pids:
            try:
                with open(f"/proc/{pid}/stat") as handle:
                    data = handle.read()
            except OSError:
                continue
            table[pid] = int(data.rsplit(")", 1)[1].split()[1])
        return table
    out = _ps(["-A", "-o", "pid=,ppid="])
    if out is None:
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            table[int(parts[0])] = int(parts[1])
    return table


def _kill(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def kill_tree(pid: int) -> None:
    table = _parents()
    if table is None:
        return
    children: dict = {}
    for child, parent in table.items():
        children.setdefault(parent, []).append(child)
    seen = {pid}
    descendants = []
    queue = [pid]
    while queue:
        current = queue.pop(0)
        for child in children.get(current, []):
            if child not in seen:
                seen.add(child)
                descendants.append(child)
                queue.append(child)
    for child in reversed(descendants):
        _kill(child)
    _kill(pid)


def _marks():
    """(pid, HOTDOCS_RUNS) for each process of this user, or None."""
    marks = []
    if sys.platform.startswith("linux"):
        pids = _proc_pids()
        if pids is None:
            return None
        uid = os.getuid()
        for pid in pids:
            try:
                if os.stat(f"/proc/{pid}").st_uid != uid:
                    continue
                with open(f"/proc/{pid}/environ", "rb") as handle:
                    data = handle.read()
            except OSError:
                continue
            for item in data.split(b"\0"):
                if item.startswith(b"HOTDOCS_RUNS="):
                    marks.append((pid, item[len(b"HOTDOCS_RUNS="):].decode(errors="replace")))
        return marks
    out = _ps(["-x", "-E", "-o", "pid=,command="])
    if out is None:
        return None
    for line in out.splitlines():
        words = line.split()
        if not words:
            continue
        for word in words[1:]:
            if word.startswith("HOTDOCS_RUNS="):
                marks.append((int(words[0]), word[len("HOTDOCS_RUNS="):]))
    return marks


def end_marked(token: str, run_pid: int) -> None:
    marks = _marks()
    if marks is None:
        return
    spared = {run_pid, os.getpid()}
    for pid, runs in marks:
        if token in runs.split(":") and pid not in spared:
            _kill(pid)
