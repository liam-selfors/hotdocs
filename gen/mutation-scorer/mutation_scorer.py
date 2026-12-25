"""Mutation scorer: how strong a component's passing tests are."""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import math
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BASELINE_TIMEOUT = 300
MB = 1024 * 1024
SANDBOX_LIMIT_MB = 500
EXCLUDED_DIRS = {".git", ".hotdocs", ".venv", "node_modules", "__pycache__"}
SCORER_DIR = ".hotdocs-mutation-scorer"
COVER_NAME = "hotdocs_mutation_cover"
TIMER_NAME = "hotdocs_mutation_timer"
JS_PATTERN = re.compile(r"\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s")

COVER_PLUGIN = r'''
import json
import os
import sys
import time

import pytest

_ROOT = os.environ["HOTDOCS_MUT_ROOT"]
_CODE = os.path.realpath(os.environ["HOTDOCS_MUT_CODE_DIR"])
_OUT = os.environ["HOTDOCS_MUT_COVERAGE"]
_names = {}
_outside = set()
_tests = []
_state = {"current": None}


def _rel(filename):
    if filename not in _names:
        real = os.path.realpath(filename)
        rel = None
        if real.endswith(".py") and real.startswith(_CODE + os.sep):
            rel = os.path.relpath(real, _CODE).replace(os.sep, "/")
        _names[filename] = rel
    return _names[filename]


def _record(filename, line):
    rel = _rel(filename)
    if rel is None:
        return False
    current = _state["current"]
    (_outside if current is None else current).add((rel, line))
    return True


def _node(item):
    path = str(item.path)
    if path.startswith(_ROOT + os.sep):
        path = path[len(_ROOT) + 1:]
    parts = item.nodeid.split("::", 1)
    return path + ("::" + parts[1] if len(parts) > 1 else "")


def _start():
    mon = getattr(sys, "monitoring", None)
    if mon is not None:
        for tool in range(6):
            if mon.get_tool(tool) is None:
                mon.use_tool_id(tool, "hotdocs-mutation")

                def on_line(code, line):
                    if _record(code.co_filename, line):
                        return None
                    return mon.DISABLE

                mon.register_callback(tool, mon.events.LINE, on_line)
                mon.set_events(tool, mon.events.LINE)
                return
    import threading

    def local_trace(frame, event, arg):
        if event == "line":
            _record(frame.f_code.co_filename, frame.f_lineno)
        return local_trace

    def global_trace(frame, event, arg):
        if _rel(frame.f_code.co_filename) is None:
            return None
        return local_trace

    threading.settrace(global_trace)
    sys.settrace(global_trace)


_start()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    lines = set()
    _state["current"] = lines
    began = time.perf_counter()
    yield
    took = time.perf_counter() - began
    _state["current"] = None
    _tests.append([_node(item), took, sorted(lines)])


def pytest_sessionfinish(session, exitstatus):
    with open(_OUT, "w", encoding="utf-8") as handle:
        json.dump({"tests": _tests, "outside": sorted(_outside)}, handle)
'''

TIMER_PLUGIN = r'''
import os
import time

import pytest

_ROOT = os.environ["HOTDOCS_MUT_ROOT"]
_PATH = os.environ["HOTDOCS_MUT_CURRENT"]


def _write(text):
    part = _PATH + ".part"
    with open(part, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(part, _PATH)


def _node(item):
    path = str(item.path)
    if path.startswith(_ROOT + os.sep):
        path = path[len(_ROOT) + 1:]
    parts = item.nodeid.split("::", 1)
    return path + ("::" + parts[1] if len(parts) > 1 else "")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    _write(_node(item) + "\n" + repr(time.time()))


def pytest_runtest_logfinish(nodeid, location):
    _write("")
'''


@dataclasses.dataclass
class MutationResult:
    mutation_score: float | None
    mutation_error: str | None
    faulty_tests: list
    faulty_output: dict
    mutants: int
    killed: int
    survivors: list
    shared_sites_skipped: int

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


class _Stop(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


@dataclasses.dataclass
class _RunResult:
    kind: str
    code: int
    output: str
    elapsed: float
    load_high: bool
    added: tuple


@dataclasses.dataclass
class _Mutant:
    kind: str
    adapter: object
    path: str | None
    site: object
    description: str
    where: tuple | None


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _adapter_call(kind, call):
    try:
        return call()
    except Exception as exc:
        raise _Stop(f"{kind} adapter failed: {type(exc).__name__}: {exc}") from exc


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_high():
    return os.getloadavg()[0] > os.cpu_count()


def _site_line(description):
    match = re.match(r"(.+?):(\d+):", str(description))
    return (match.group(1), int(match.group(2))) if match else None


def _py_files(code_dir):
    found = []
    for dirpath, dirnames, filenames in os.walk(code_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.endswith(".py"):
                path = Path(dirpath) / name
                found.append((path.relative_to(code_dir).as_posix(), path))
    return sorted(found)


def _copy_entry(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if os.path.islink(src):
        os.symlink(os.readlink(src), dst)
    elif os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def _scan(root):
    files = {}
    dirs = set()
    stack = [""]
    while stack:
        rel = stack.pop()
        base = os.path.join(root, rel) if rel else str(root)
        with os.scandir(base) as entries:
            for entry in entries:
                child = f"{rel}/{entry.name}" if rel else entry.name
                if entry.name == "__pycache__" or child == SCORER_DIR:
                    continue
                if entry.is_dir(follow_symlinks=False):
                    dirs.add(child)
                    stack.append(child)
                else:
                    st = entry.stat(follow_symlinks=False)
                    files[child] = (st.st_size, st.st_mtime_ns)
    return files, dirs


def _count(root, max_entries=math.inf, max_bytes=math.inf):
    entries = 0
    size = 0
    stack = [str(root)]
    while stack:
        current = stack.pop()
        try:
            scanner = os.scandir(current)
        except OSError:
            continue
        with scanner:
            for entry in scanner:
                entries += 1
                try:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    else:
                        size += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
                if entries > max_entries or size > max_bytes:
                    return entries, size
    return entries, size


def _descendants(pid):
    out = subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found = []
    stack = [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found


def _kill(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _kill_tree(proc):
    for pid in _descendants(proc.pid):
        _kill(pid)
    try:
        proc.kill()
    except OSError:
        pass
    proc.wait()


def _marked_processes():
    found = []
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-ww", "-x", "-o", "pid=,command="], capture_output=True
        ).stdout.decode("utf-8", "replace")
        for line in out.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2 and parts[0].isdigit():
                match = re.search(r"(?:^|\s)HOTDOCS_RUNS=(\S*)", parts[1])
                if match:
                    found.append((int(parts[0]), match.group(1)))
        return found
    uid = os.getuid()
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            if os.stat(f"/proc/{name}").st_uid != uid:
                continue
            with open(f"/proc/{name}/environ", "rb") as handle:
                data = handle.read()
        except OSError:
            continue
        for item in data.split(b"\0"):
            if item.startswith(b"HOTDOCS_RUNS="):
                found.append((int(name), item[len(b"HOTDOCS_RUNS="):].decode("utf-8", "replace")))
    return found


def _kill_marked(token, run_pid):
    me = os.getpid()
    for pid, runs in _marked_processes():
        if pid not in (me, run_pid) and token in runs.split(":"):
            _kill(pid)


class _Job:
    def __init__(self, tmp, slug):
        self.tmp = tmp
        self.code_dir = tmp / "gen" / slug
        self.scorer_dir = tmp / SCORER_DIR
        self.files = {}
        self.dirs = set()
        self.base = (0, 0)

    def restore(self, repo_root):
        files, dirs = _scan(self.tmp)
        for rel in files:
            if rel not in self.files:
                os.unlink(self.tmp / rel)
        for rel in sorted(dirs - self.dirs, key=len):
            target = self.tmp / rel
            if os.path.lexists(target):
                shutil.rmtree(target)
        for rel in sorted(self.dirs):
            (self.tmp / rel).mkdir(parents=True, exist_ok=True)
        for rel, stamp in self.files.items():
            if files.get(rel) != stamp:
                target = self.tmp / rel
                if os.path.lexists(target):
                    os.unlink(target)
                _copy_entry(repo_root / rel, target)
                st = os.lstat(target)
                self.files[rel] = (st.st_size, st.st_mtime_ns)

    def over_cap(self, caps):
        max_entries = self.base[0] + caps[0]
        max_bytes = self.base[1] + caps[1]
        entries, size = _count(self.tmp, max_entries, max_bytes)
        return entries > max_entries or size > max_bytes


class _Scorer:
    def __init__(self, component_id, repo_root, tests, environment):
        self.component_id = component_id
        self.slug = component_id.removeprefix("comp-")
        self.repo_root = Path(repo_root)
        self.repo_resolved = self.repo_root.resolve()
        self.tests = list(tests)
        self.active = list(tests)
        self.env = environment
        self.jobs = []
        self.faulty = []
        self.faulty_output = {}
        self.skipped = 0
        self.order = []
        self.cov_time = {}
        self.cov_lines = {}
        self.outside = set()
        self.test_limits = {}
        self.baseline_time = 0.0
        self.mutant_limit = 2.0
        self.added = (0, 0)
        self.caps = (0, 0)

    def result(self, score=None, error=None, mutants=0, killed=0, survivors=()):
        return MutationResult(
            mutation_score=score,
            mutation_error=error,
            faulty_tests=list(self.faulty),
            faulty_output=dict(self.faulty_output),
            mutants=mutants,
            killed=killed,
            survivors=list(survivors),
            shared_sites_skipped=self.skipped,
        )

    def cleanup(self):
        for job in self.jobs:
            shutil.rmtree(job.tmp, ignore_errors=True)

    # -- the sandbox ---------------------------------------------------

    def _git_listing(self):
        try:
            proc = subprocess.run(
                ["git", "ls-files", "-co", "--exclude-standard", "-z"],
                cwd=self.repo_root,
                capture_output=True,
            )
        except OSError:
            return None
        if proc.returncode != 0:
            return None
        return [p for p in os.fsdecode(proc.stdout).split("\0") if p]

    def _copy_repo(self, tmp):
        listing = self._git_listing()
        if listing is None:
            listing = []
            total = 0
            for dirpath, dirnames, filenames in os.walk(self.repo_root):
                dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
                for name in list(dirnames) + filenames:
                    path = Path(dirpath) / name
                    if name in filenames or os.path.islink(path):
                        listing.append(path.relative_to(self.repo_root).as_posix())
                        total += os.lstat(path).st_size
            if total > SANDBOX_LIMIT_MB * MB:
                raise _Stop(f"sandbox copy over 500 MB outside git: {total // MB} MB")
        for rel in listing:
            src = self.repo_root / rel
            if os.path.lexists(src):
                _copy_entry(src, tmp / rel)
        code = tmp / "gen" / self.slug
        if os.path.islink(code):
            os.unlink(code)
        elif code.exists():
            shutil.rmtree(code)
        shutil.copytree(
            self.repo_root / "gen" / self.slug,
            code,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )

    def _new_job(self):
        tmp = Path(tempfile.mkdtemp()).resolve()
        job = _Job(tmp, self.slug)
        self.jobs.append(job)
        self._copy_repo(tmp)
        job.files, job.dirs = _scan(tmp)
        job.scorer_dir.mkdir(exist_ok=True)
        (job.scorer_dir / f"{COVER_NAME}.py").write_text(COVER_PLUGIN, encoding="utf-8")
        (job.scorer_dir / f"{TIMER_NAME}.py").write_text(TIMER_PLUGIN, encoding="utf-8")
        job.base = _count(tmp)
        return job

    def _paths(self, job, tests):
        paths = []
        for test in tests:
            path = Path(test).resolve()
            if path.is_relative_to(self.repo_resolved):
                paths.append(str(job.tmp / path.relative_to(self.repo_resolved)))
            else:
                paths.append(str(path))
        return paths

    # -- language outside an asset -------------------------------------

    def _check_language(self, job):
        for rel, path in _py_files(job.code_dir):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            docstrings = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                    first = node.body[0]
                    if (
                        isinstance(first, ast.Expr)
                        and isinstance(first.value, ast.Constant)
                        and isinstance(first.value.value, str)
                    ):
                        docstrings.add(id(first.value))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and id(node) not in docstrings
                    and len(node.value) >= 200
                    and JS_PATTERN.search(node.value)
                    and (";" in node.value or "{" in node.value)
                ):
                    raise _Stop(
                        f"javascript in a string at {rel}:{node.lineno}; "
                        "declare it as an asset (specs/architecture/asset-kinds.md)"
                    )

    # -- runs ----------------------------------------------------------

    def _run(self, job, items, timeout, extra=(), plugin=None, mutant=False, measure=False):
        run_dir = tempfile.mkdtemp(dir=job.tmp)
        token = secrets.token_hex(16)
        out_path = job.scorer_dir / f"out-{token}.log"
        node_path = job.scorer_dir / f"node-{token}"
        env = dict(os.environ)
        env_for = _get(self.env, "env_for")
        env.update({str(k): str(v) for k, v in dict(env_for(job.code_dir)).items()})
        python_path = [str(job.code_dir)]
        if plugin:
            python_path.append(str(job.scorer_dir))
        python_path.append(str(_get(self.env, "plugin_dir")))
        env["PYTHONPATH"] = os.pathsep.join(python_path)
        env["TMPDIR"] = run_dir
        env["TMP"] = run_dir
        env["TEMP"] = run_dir
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        inherited = os.environ.get("HOTDOCS_RUNS")
        env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
        env["HOTDOCS_MUT_ROOT"] = str(job.tmp)
        env["HOTDOCS_MUT_CODE_DIR"] = str(job.code_dir)
        env["HOTDOCS_MUT_CURRENT"] = str(node_path)
        env["HOTDOCS_MUT_COVERAGE"] = str(job.scorer_dir / "coverage.json")
        cmd = [
            str(_get(self.env, "interpreter")),
            "-m",
            "pytest",
            *list(_get(self.env, "pytest_args")()),
            "--noconftest",
            *extra,
        ]
        if plugin:
            cmd += ["-p", plugin]
        cmd += list(items)
        kind = "exit"
        load_high = False
        added = (0, 0)
        proc = None
        start = time.monotonic()
        try:
            with open(out_path, "wb") as out:
                proc = subprocess.Popen(
                    cmd,
                    cwd=job.code_dir,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                deadline = start + timeout
                counted = start
                while proc.poll() is None:
                    now = time.monotonic()
                    if now >= deadline or (mutant and self._test_over(node_path)):
                        load_high = _load_high()
                        kind = "timeout"
                        break
                    if mutant and now - counted >= 1.0:
                        counted = now
                        if job.over_cap(self.caps):
                            kind = "cap"
                            break
                    time.sleep(0.02)
                elapsed = time.monotonic() - start
                if kind != "exit":
                    _kill_tree(proc)
                proc.wait()
            _kill_marked(token, proc.pid)
            if measure:
                entries, size = _count(job.tmp)
                added = (entries - job.base[0], size - job.base[1])
            output = out_path.read_bytes().decode("utf-8", "replace")
        finally:
            if proc is not None and proc.poll() is None:
                _kill_tree(proc)
                _kill_marked(token, proc.pid)
            shutil.rmtree(run_dir, ignore_errors=True)
            for leftover in (out_path, node_path, job.scorer_dir / f"node-{token}.part"):
                leftover.unlink(missing_ok=True)
        return _RunResult(kind, proc.returncode, output, elapsed, load_high, added)

    def _run_settled(self, job, items, timeout, **options):
        run = self._run(job, items, timeout, **options)
        if run.kind == "exit" and run.code < 0:
            run = self._run(job, items, timeout, **options)
        return run

    def _test_over(self, node_path):
        try:
            text = node_path.read_text(encoding="utf-8")
        except OSError:
            return False
        nid, _, stamp = text.rpartition("\n")
        limit = self.test_limits.get(nid)
        return limit is not None and time.time() - float(stamp) > limit

    # -- baseline, faulty tests, coverage ------------------------------

    def _baseline(self, job, tests):
        run = self._run_settled(job, self._paths(job, tests), BASELINE_TIMEOUT, measure=True)
        if run.kind == "exit" and run.code == 0:
            self.baseline_time = run.elapsed
            self.added = run.added
            return None
        if run.kind == "timeout":
            message = f"mutation baseline timed out in the sandbox after {BASELINE_TIMEOUT} seconds"
        elif run.code < 0:
            message = f"mutation baseline killed in the sandbox by signal {-run.code}"
        else:
            message = f"mutation baseline failed in the sandbox: pytest exited {run.code}"
        if run.output:
            message += "\n" + "\n".join(run.output.splitlines()[-40:])
        return message

    def _find_faulty(self, job):
        for test in self.tests:
            run = self._run_settled(job, self._paths(job, [test]), BASELINE_TIMEOUT)
            if run.kind != "exit" or run.code != 0:
                self.faulty.append(test)
                self.faulty_output[test] = "\n".join(run.output.splitlines()[-20:])

    def _coverage(self, job):
        out = job.scorer_dir / "coverage.json"
        run = self._run(job, self._paths(job, self.active), BASELINE_TIMEOUT, plugin=COVER_NAME)
        if run.kind != "exit" or run.code != 0 or not out.is_file():
            return
        data = json.loads(out.read_text(encoding="utf-8"))
        tests = data["tests"]
        self.order = [entry[0] for entry in tests]
        self.cov_time = {entry[0]: float(entry[1]) for entry in tests}
        self.cov_lines = {entry[0]: {(rel, int(line)) for rel, line in entry[2]} for entry in tests}
        self.outside = {(rel, int(line)) for rel, line in data["outside"]}
        self.test_limits = {nid: max(2.0, 10 * took) for nid, took in self.cov_time.items()}

    # -- sites ---------------------------------------------------------

    def _load_adapter(self, kind):
        module = kind.replace("-", "_")
        rel = Path("gen") / f"kind-{kind}" / f"kind_{module}.py"
        path = self.repo_root / rel
        if not path.exists():
            path = _tool_root() / rel
        name = f"kind_{module}"
        spec = importlib.util.spec_from_file_location(name, path)
        loaded = importlib.util.module_from_spec(spec)
        sys.modules[name] = loaded
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec.loader.exec_module(loaded)
        finally:
            sys.dont_write_bytecode = previous
        return loaded

    def _shared_blocks(self):
        library = self.repo_root / "specs" / "components" / self.slug / "interface" / "library.md"
        if not library.is_file():
            return {}
        docs = []
        for line in library.read_text(encoding="utf-8").splitlines():
            if line.startswith("Implements:"):
                docs = [p.strip().strip("`").strip() for p in line[len("Implements:"):].split(",") if p.strip()]
                break
        blocks = {}
        for doc in docs:
            path = self.repo_root / doc
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            i = 0
            while i < len(lines):
                match = re.fullmatch(
                    r"(`{3,}|~{3,})\s*python\s+shared=([a-z][a-z0-9]*(?:-[a-z0-9]+)*)", lines[i].strip()
                )
                if match is None:
                    i += 1
                    continue
                fence = match.group(1)
                j = i + 1
                while j < len(lines):
                    stripped = lines[j].strip()
                    if stripped.startswith(fence) and set(stripped) == {fence[0]}:
                        break
                    j += 1
                body = [text.rstrip() for text in lines[i + 1:j]]
                k = j + 1
                while k < len(lines) and not lines[k].strip():
                    k += 1
                owner = lines[k].strip() if k < len(lines) else ""
                if owner != f"Tested by: comp-{self.slug}":
                    blocks[match.group(2)] = body
                i = j + 1
        return blocks

    def _shared_ranges(self, code_dir):
        blocks = self._shared_blocks()
        ranges = {}
        if not blocks:
            return ranges
        for rel, path in _py_files(code_dir):
            lines = path.read_text(encoding="utf-8").splitlines()
            i = 0
            while i < len(lines):
                match = re.fullmatch(r"# hotdocs-shared begin (\S+)", lines[i].rstrip())
                if match and match.group(1) in blocks:
                    end_marker = f"# hotdocs-shared end {match.group(1)}"
                    end = next((k for k in range(i + 1, len(lines)) if lines[k].rstrip() == end_marker), None)
                    if end is not None and [text.rstrip() for text in lines[i + 1:end]] == blocks[match.group(1)]:
                        ranges.setdefault(rel, []).append((i + 1, end + 1))
                        i = end + 1
                        continue
                i += 1
        return ranges

    def _mutants(self, job):
        python = self._load_adapter("python")
        sites = list(_adapter_call("python", lambda: python.strength_sites(job.code_dir)))
        ranges = self._shared_ranges(job.code_dir)
        mutants = []
        for site in sites:
            description = _get(site, "description")
            where = _site_line(description)
            if where is not None and any(a <= where[1] <= b for a, b in ranges.get(where[0], ())):
                self.skipped += 1
                continue
            mutants.append(_Mutant("python", python, None, site, description, where))
        for asset in list(_get(self.env, "assets"))[1:]:
            kind = _get(asset, "kind")
            path = _get(asset, "path")
            adapter = self._load_adapter(kind)
            target = job.code_dir / path
            for site in list(_adapter_call(kind, lambda: adapter.strength_sites(target))):
                mutants.append(_Mutant(kind, adapter, path, site, _get(site, "description"), None))
        return mutants

    # -- mutants -------------------------------------------------------

    def _job_count(self):
        raw = os.environ.get("HOTDOCS_MUTATION_JOBS", "").strip()
        count = int(raw) if raw.isdigit() and int(raw) > 0 else 2
        component = self.repo_root / "specs" / "components" / self.slug / "component.md"
        if component.is_file():
            lines = component.read_text(encoding="utf-8").splitlines()
            if lines and lines[0].strip() == "---":
                for line in lines[1:]:
                    if line.strip() == "---":
                        break
                    key, _, value = line.partition(":")
                    if key.strip() == "mutation_jobs" and value.strip() == "1":
                        count = 1
        return count

    def _plans(self, job, mutant):
        if mutant.where is None or not self.order:
            return [self._paths(job, self.active)]
        line = tuple(mutant.where)
        covering = [n for n in self.order if line in self.outside or line in self.cov_lines[n]]
        covering.sort(key=self.cov_time.__getitem__)
        chosen = set(covering)
        rest = [n for n in self.order if n not in chosen]
        return [[os.path.join(str(job.tmp), n) for n in group] for group in (covering, rest) if group]

    def _mutant_runs(self, job, mutant):
        deadline = time.monotonic() + self.mutant_limit
        for items in self._plans(job, mutant):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "deferred" if _load_high() else "killed"
            run = self._run(job, items, remaining, extra=["-x"], plugin=TIMER_NAME, mutant=True)
            if run.kind == "cap":
                return "killed"
            if run.kind == "timeout":
                return "deferred" if run.load_high else "killed"
            if run.code != 0:
                return "killed"
        return "survived"

    def _run_mutant(self, job, mutant, rerun=False):
        target = job.code_dir if mutant.path is None else job.code_dir / mutant.path
        try:
            _adapter_call(mutant.kind, lambda: mutant.adapter.apply_site(target, mutant.site))
            outcome = self._mutant_runs(job, mutant)
        finally:
            job.restore(self.repo_root)
        return "killed" if rerun and outcome == "deferred" else outcome

    def _run_mutants(self, mutants):
        total = len(mutants)
        if not total:
            return []
        while len(self.jobs) < min(self._job_count(), total):
            self._new_job()
        outcomes = [None] * total
        lock = threading.Lock()
        next_index = [len(self.jobs)]
        failures = []

        def worker(k):
            job = self.jobs[k]
            index = k
            while index is not None:
                try:
                    outcomes[index] = self._run_mutant(job, mutants[index])
                except Exception as exc:
                    with lock:
                        failures.append((index, exc))
                    return
                with lock:
                    if next_index[0] < total and not failures:
                        index = next_index[0]
                        next_index[0] += 1
                    else:
                        index = None

        threads = [threading.Thread(target=worker, args=(k,)) for k in range(len(self.jobs))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if failures:
            raise min(failures, key=lambda failure: failure[0])[1]
        for index, outcome in enumerate(outcomes):
            if outcome == "deferred":
                outcomes[index] = self._run_mutant(self.jobs[0], mutants[index], rerun=True)
        return outcomes

    # -- the whole score -----------------------------------------------

    def run(self):
        job = self._new_job()
        self._check_language(job)
        message = self._baseline(job, self.tests)
        if message is not None:
            self._find_faulty(job)
            if not self.faulty:
                raise _Stop(message)
            self.active = [t for t in self.tests if t not in self.faulty]
            if not self.active:
                return self.result()
            message = self._baseline(job, self.active)
            if message is not None:
                raise _Stop(message)
        self.mutant_limit = max(2.0, 10 * self.baseline_time)
        self.caps = (max(50000, 10 * self.added[0]), max(2 * 1024 ** 3, 10 * self.added[1]))
        self._coverage(job)
        mutants = self._mutants(job)
        outcomes = self._run_mutants(mutants)
        killed = outcomes.count("killed")
        survivors = [m.description for m, o in zip(mutants, outcomes) if o != "killed"]
        score_value = killed / len(mutants) if mutants else 1.0
        return self.result(score_value, None, len(mutants), killed, survivors)


def score(component_id: str, repo_root: Path, tests: list[str], environment) -> MutationResult:
    scorer = _Scorer(component_id, repo_root, tests, environment)
    if not scorer.tests:
        return scorer.result()
    try:
        return scorer.run()
    except _Stop as stop:
        return scorer.result(error=stop.message)
    except Exception as exc:
        return scorer.result(error=f"mutation run failed: {type(exc).__name__}: {exc}")
    finally:
        scorer.cleanup()
