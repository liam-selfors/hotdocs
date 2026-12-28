"""Run environment: provisions asset kinds and test drivers, writes the run plugin."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


_PROFILE = (
    "(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))"
    '(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
)

_TOOL_ARGS = {
    "unshare": ["--user", "--map-current-user", "--pid", "--fork", "--mount", "--mount-proc"],
    "bwrap": ["--unshare-pid", "--die-with-parent", "--dev-bind", "/", "/", "--proc", "/proc"],
}

_CANDIDATES = {
    "darwin": [("sandbox-exec", ["-p", _PROFILE], "/usr/bin/true")],
    "linux": [
        ("unshare", _TOOL_ARGS["unshare"], "/bin/true"),
        ("bwrap", _TOOL_ARGS["bwrap"], "/bin/true"),
    ],
}

_MARK = "HOTDOCS_FIXTURE_RESULT "

_PLUGIN = '''"""hotdocs run plugin: the asset_runner fixture and each test driver's fixture."""
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


def _load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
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
    root = os.environ.get("HOTDOCS_SCREENSHOTS")
    if not root:
        return
    target = Path(root) / Path(str(request.path)).stem
    shutil.rmtree(target, ignore_errors=True)
    for png in sorted((tmp_path / "screenshots").glob("*.png")):
        try:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(png, target / png.name)
        except OSError:
            continue


def _driver_fixture(entry):
    @pytest.fixture(name=entry["fixture"])
    def _fixture(request, tmp_path):
        module = _load(entry["adapter"])
        session = module.open_session(Path(entry["repo_root"]), tmp_path)
        try:
            yield session
        finally:
            session.close()
            _keep_screenshots(request, tmp_path)

    return _fixture


for _index, _entry in enumerate(json.loads(os.environ.get("HOTDOCS_DRIVERS", "[]"))):
    globals()["hotdocs_driver_fixture_%d" % _index] = _driver_fixture(_entry)
'''

_FRONT = re.compile(r"\A---[ \t]*\r?\n(.*?)^---[ \t]*$", re.S | re.M)


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parent)


def _hash(path):
    if path is None or not Path(path).is_file():
        return None
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _frontmatter(path):
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    match = _FRONT.match(text)
    return match.group(1).splitlines() if match else []


def _list_line(lines, key):
    for line in lines:
        if line.startswith(key + ":"):
            inner = line.partition("[")[2].partition("]")[0]
            return [item.strip() for item in inner.split(",") if item.strip()]
    return []


def _scalar(lines, key):
    for line in lines:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip().strip("'\"")
    return None


def _adapter_path(repo_root, prefix, name):
    rel = Path("gen", f"{prefix}-{name}", f"{prefix}_{name.replace('-', '_')}.py")
    for root in (repo_root, _tool_root()):
        if (root / rel).is_file():
            return root / rel
    return None


def _load_adapter(path, name):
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


def _provision(repo_root, prefix, name, unknown, reports, modules):
    """Provision one adapter; returns (ok, failure_message)."""
    adapter = _adapter_path(repo_root, prefix, name)
    if adapter is None:
        return False, f"{unknown}: {name}"
    try:
        module = _load_adapter(adapter, f"{prefix}_{name.replace('-', '_')}")
        report = module.provision(repo_root)
    except Exception as exc:
        return False, f"{name} adapter failed: {type(exc).__name__}: {exc}"
    reports[name] = report
    modules[name] = module
    if not _get(report, "ok"):
        return False, _get(report, "reason")
    return True, None


def _environment(report):
    return dict(_get(report, "versions", {})), _get(report, "lockfile_sha256")


def _write_plugin(repo_root, slug, interpreter):
    """Write the plugin directory; returns (failure_message, plugin_dir)."""
    fixtures = []
    if slug is not None:
        fixtures = sorted(
            (repo_root / "specs" / "components" / slug / "acceptance" / "fixtures").glob("*.py")
        )
    rel = f"specs/components/{slug}/acceptance/fixtures/"
    for file in fixtures:
        if not file.stem.isidentifier():
            return f"fixture {rel}{file.name}: name is not an identifier", None
    plugin_dir = tempfile.mkdtemp()
    Path(plugin_dir, "hotdocs_run_plugins.py").write_text(_PLUGIN, encoding="utf-8")
    if not fixtures:
        return None, plugin_dir
    package = Path(plugin_dir, "hotdocs_fixtures")
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    for file in fixtures:
        (package / file.name).write_bytes(file.read_bytes())
    script = (
        "import importlib, json\n"
        f"for name in {[file.stem for file in fixtures]!r}:\n"
        "    try:\n"
        "        importlib.import_module('hotdocs_fixtures.' + name)\n"
        "    except BaseException as exc:\n"
        f"        print({_MARK!r} + json.dumps([name, type(exc).__name__, str(exc)]))\n"
        "        break\n"
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = plugin_dir
    env["HOTDOCS_CONTAINED"] = "1"
    done = subprocess.run(
        containment().prefix() + [str(interpreter), "-B", "-c", script],
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    for line in done.stdout.splitlines():
        if line.startswith(_MARK):
            name, kind, message = json.loads(line[len(_MARK):])
            shutil.rmtree(plugin_dir, ignore_errors=True)
            return f"fixture {rel}{name}.py failed to import: {kind}: {message}", None
    return None, plugin_dir


@dataclass
class RunEnvironment:
    ok: bool
    failure_message: str | None
    interpreter: str | None
    assets: list
    drivers: list
    plugin_dir: str | None
    _assets_env: list = field(default_factory=list, repr=False, compare=False)
    _drivers_env: list = field(default_factory=list, repr=False, compare=False)
    _repo_root: Path | None = field(default=None, repr=False, compare=False)
    _slug: str | None = field(default=None, repr=False, compare=False)

    def pytest_args(self) -> list[str]:
        return ["-p", "hotdocs_run_plugins"]

    def driver_fixtures(self) -> list[str]:
        return [entry["fixture"] for entry in self._drivers_env]

    def env_for(self, code_dir: Path) -> dict[str, str]:
        code_dir = Path(code_dir)
        env = {
            "HOTDOCS_ASSETS": json.dumps(
                [
                    {
                        "path": entry["path"],
                        "file": str(code_dir.absolute() / entry["path"]),
                        "adapter": entry["adapter"],
                    }
                    for entry in self._assets_env
                ]
            ),
            "HOTDOCS_DRIVERS": json.dumps(self._drivers_env),
        }
        if self._slug is not None and code_dir.resolve() == (
            self._repo_root / "gen" / self._slug
        ).resolve():
            env["HOTDOCS_SCREENSHOTS"] = str(
                self._repo_root / ".hotdocs" / "screenshots" / self._slug
            )
        return env

    def close(self) -> None:
        if self.plugin_dir:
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


def _prepare(repo_root, assets, driver_names, slug):
    kind_reports, kind_modules = {}, {}
    failure = None
    ok = True
    for kind in dict.fromkeys(["python"] + [kind for kind, _ in assets]):
        ok, failure = _provision(
            repo_root, "kind", kind, "unknown asset kind", kind_reports, kind_modules
        )
        if not ok:
            break
    names = sorted(set(driver_names))
    driver_reports, driver_modules = {}, {}
    if ok:
        for name in names:
            ok, failure = _provision(
                repo_root, "driver", name, "unknown test driver", driver_reports, driver_modules
            )
            if not ok:
                break

    asset_entries = []
    for kind, path in [("python", ".")] + list(assets):
        versions, lockfile = _environment(kind_reports.get(kind))
        asset_entries.append(
            {
                "kind": kind,
                "path": path,
                "definition_sha256": _hash(
                    repo_root / "specs" / "architecture" / f"asset-kind-{kind}.md"
                ),
                "adapter_sha256": _hash(_adapter_path(repo_root, "kind", kind)),
                "versions": versions,
                "lockfile_sha256": lockfile,
            }
        )
    driver_entries = []
    for name in names:
        versions, lockfile = _environment(driver_reports.get(name))
        driver_entries.append(
            {
                "name": name,
                "definition_sha256": _hash(
                    repo_root / "specs" / "architecture" / f"test-driver-{name}.md"
                ),
                "adapter_sha256": _hash(_adapter_path(repo_root, "driver", name)),
                "versions": versions,
                "lockfile_sha256": lockfile,
            }
        )

    if not ok:
        return RunEnvironment(False, failure, None, asset_entries, driver_entries, None)

    interpreter = _get(kind_reports["python"], "interpreter")
    failure, plugin_dir = _write_plugin(repo_root, slug, interpreter)
    if failure is not None:
        return RunEnvironment(False, failure, None, asset_entries, driver_entries, None)

    return RunEnvironment(
        True,
        None,
        interpreter,
        asset_entries,
        driver_entries,
        plugin_dir,
        _assets_env=[
            {"path": path, "adapter": str(_adapter_path(repo_root, "kind", kind))}
            for kind, path in assets
        ],
        _drivers_env=[
            {
                "name": name,
                "fixture": getattr(driver_modules[name], "FIXTURE", None),
                "adapter": str(_adapter_path(repo_root, "driver", name)),
                "repo_root": str(repo_root),
            }
            for name in names
        ],
        _repo_root=repo_root,
        _slug=slug,
    )


def prepare(component_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root).absolute()
    slug = component_id.removeprefix("comp-")
    front = _frontmatter(repo_root / "specs" / "components" / slug / "component.md")
    assets = []
    for item in _list_line(front, "assets"):
        kind, _, path = item.partition(":")
        assets.append((kind, path))
    return _prepare(repo_root, assets, _list_line(front, "drivers"), slug)


def prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment:
    repo_root = Path(repo_root).absolute()
    drivers = []
    for md in sorted((repo_root / "specs" / "product").glob("*.md")):
        front = _frontmatter(md)
        if _scalar(front, "id") == capability_id:
            drivers = _list_line(front, "drivers")
            break
    return _prepare(repo_root, [], drivers, None)


# --- Containing a run -------------------------------------------------------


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
                profile += (
                    '(deny file-write*)(allow file-write* (subpath "'
                    + os.path.realpath(writable)
                    + '") (literal "/dev/null") (literal "/dev/tty") '
                    '(literal "/dev/dtracehelper") (regex #"^/dev/fd/") (regex #"^/dev/ttys"))'
                )
            return [self._path, "-p", profile]
        return [self._path, *_TOOL_ARGS[self.tool]]

    def to_dict(self) -> dict:
        return {"contained": self.contained, "note": self.note, "tool": self.tool}


def _refusal(command):
    """None when the probe exits 0 within 10 seconds, else the first line of its output."""
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    if done.returncode == 0:
        return None
    text = done.stderr + "\n" + done.stdout
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def containment() -> Containment:
    if os.environ.get("HOTDOCS_CONTAINED") == "1":
        return Containment(True, "contained by the caller", None)
    if sys.platform == "darwin":
        candidates = _CANDIDATES["darwin"]
    elif sys.platform.startswith("linux"):
        candidates = _CANDIDATES["linux"]
    else:
        candidates = []
    reasons = []
    for tool, args, true in candidates:
        path = shutil.which(tool)
        if path is None:
            reasons.append(f"{tool} not found")
            continue
        refusal = _refusal([path, *args, true])
        if refusal is None:
            return Containment(True, f"contained by {tool}", tool, path)
        reasons.append(f"{tool} refused: {refusal}")
    if "bwrap not found" in reasons:
        reasons.append("installing bubblewrap (bwrap) may allow containment")
    note = "not contained: " + "; ".join(reasons)
    print(f"hotdocs: warning: test runs are {note}", file=sys.stderr)
    return Containment(False, note, None)


# --- When a run is not contained ---------------------------------------------


def _parse(path):
    try:
        return ast.parse(Path(path).read_bytes())
    except (OSError, SyntaxError, ValueError):
        return None


def _imported(tree, module, wanted):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            names.update(a.asname or a.name for a in node.names if a.name in wanted)
    return names


_SIGNAL_FUNCS = {"os": {"kill", "killpg"}, "signal": {"pthread_kill"}}
_SUBPROCESS_FUNCS = {"run", "call", "check_call", "check_output", "Popen"}


def _signal_names(tree):
    return _imported(tree, "os", _SIGNAL_FUNCS["os"]) | _imported(
        tree, "signal", _SIGNAL_FUNCS["signal"]
    )


def _is_signal_call(call, names):
    func = call.func
    if isinstance(func, ast.Attribute):
        return isinstance(func.value, ast.Name) and func.attr in _SIGNAL_FUNCS.get(
            func.value.id, ()
        )
    return isinstance(func, ast.Name) and func.id in names


def _low_pid(arg):
    return (
        isinstance(arg, ast.Constant) and type(arg.value) is int and arg.value <= 0
    ) or (isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub))


def unsafe_signals(paths: list[Path]) -> list[str]:
    findings = []
    for path in paths:
        if Path(path).suffix != ".py":
            continue
        tree = _parse(path)
        if tree is None:
            continue
        names = _signal_names(tree)
        calls = sorted(
            (
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and node.args
                and _is_signal_call(node, names)
                and _low_pid(node.args[0])
            ),
            key=lambda node: (node.lineno, node.col_offset),
        )
        findings.extend(
            f"{path}:{call.lineno}: signals PID {ast.unparse(call.args[0])}" for call in calls
        )
    return findings


def _sends(call, names, subprocess_names):
    func = call.func
    if _is_signal_call(call, names):
        return True
    if isinstance(func, ast.Attribute) and func.attr in ("kill", "terminate", "send_signal"):
        return True
    runs = (
        isinstance(func, ast.Attribute)
        and isinstance(func.value, ast.Name)
        and func.value.id == "subprocess"
    ) or (isinstance(func, ast.Name) and func.id in subprocess_names)
    if runs and call.args and isinstance(call.args[0], (ast.List, ast.Tuple)) and call.args[0].elts:
        first = call.args[0].elts[0]
        return isinstance(first, ast.Constant) and first.value in ("kill", "pkill")
    return False


def signalling_lines(path: Path) -> set[int]:
    tree = _parse(path)
    if tree is None:
        return set()
    names = _signal_names(tree)
    subprocess_names = _imported(tree, "subprocess", _SUBPROCESS_FUNCS)
    functions = [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    calls = {
        function: [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        for function in functions
    }
    sending = {
        function
        for function in functions
        if any(_sends(call, names, subprocess_names) for call in calls[function])
    }
    while True:
        senders = {function.name for function in sending}
        more = {
            function
            for function in functions
            if function not in sending
            and any(
                isinstance(call.func, ast.Name) and call.func.id in senders
                for call in calls[function]
            )
        }
        if not more:
            break
        sending |= more
    return {
        line
        for function in sending
        for line in range(function.lineno, function.end_lineno + 1)
    }


# --- Timeouts and ending a run -----------------------------------------------


def _ps(args):
    try:
        return subprocess.run(
            ["/bin/ps", *args], capture_output=True, text=True, errors="replace"
        ).stdout
    except OSError:
        return None


def _kill(pid):
    if pid <= 1:
        return
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _proc_entries():
    try:
        return [entry for entry in os.listdir("/proc") if entry.isdigit()]
    except OSError:
        return None


def _parent_links():
    if sys.platform.startswith("linux"):
        entries = _proc_entries()
        if entries is None:
            return None
        links = []
        for entry in entries:
            try:
                stat = Path("/proc", entry, "stat").read_text(errors="replace")
            except OSError:
                continue
            fields = stat[stat.rfind(")") + 1:].split()
            links.append((int(entry), int(fields[1])))
        return links
    out = _ps(["-A", "-o", "pid=,ppid="])
    if out is None:
        return None
    links = []
    for line in out.splitlines():
        fields = line.split()
        if len(fields) == 2:
            links.append((int(fields[0]), int(fields[1])))
    return links


def kill_tree(pid: int) -> None:
    if pid <= 1:
        return
    links = _parent_links()
    if links is None:
        return
    children = {}
    for child, parent in links:
        children.setdefault(parent, []).append(child)
    found, stack, seen = [], [pid], {pid}
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in seen:
                seen.add(child)
                found.append(child)
                stack.append(child)
    for target in found + [pid]:
        _kill(target)


def _holds(variable, token):
    return variable.startswith("HOTDOCS_RUNS=") and token in variable[len("HOTDOCS_RUNS="):].split(":")


def _marked(token):
    pids = []
    if sys.platform.startswith("linux"):
        uid = os.getuid()
        for entry in _proc_entries() or []:
            try:
                if os.stat(f"/proc/{entry}").st_uid != uid:
                    continue
                environ = Path("/proc", entry, "environ").read_bytes()
            except OSError:
                continue
            if any(_holds(v, token) for v in environ.decode(errors="replace").split("\0")):
                pids.append(int(entry))
        return pids
    out = _ps(["-x", "-E", "-o", "pid=,command="])
    for line in (out or "").splitlines():
        fields = line.split()
        if any(_holds(v, token) for v in fields[1:]):
            pids.append(int(fields[0]))
    return pids


def end_marked(token: str, run_pid: int) -> None:
    own = os.getpid()
    for pid in _marked(token):
        if pid not in (run_pid, own):
            _kill(pid)
