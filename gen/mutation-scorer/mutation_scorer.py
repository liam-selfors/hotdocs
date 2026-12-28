"""Mutation scorer (comp-mutation-scorer).

Copies a component's code into a sandbox, makes one small wrong change at a
time to its Python and to each declared asset, and reports the share of
those mutants the component's passing tests catch
(`specs/architecture/mutation-runs.md`).
"""

from __future__ import annotations

import ast
import functools
import importlib.util
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

BASELINE_TIMEOUT = 300
SIZE_LIMIT = 500 * 1024 * 1024
MB = 1024 * 1024
EXCLUDED_DIRS = {".git", ".hotdocs", ".venv", "node_modules", "__pycache__"}
JS_RE = re.compile(r"\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s")
SITE_RE = re.compile(r"^(.*?):(\d+):")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})\s*python\s+shared=([a-z][a-z0-9]*(?:-[a-z0-9]+)*)\s*$")
BEGIN_RE = re.compile(r"# hotdocs-shared begin (\S+)")
JOBS_RE = re.compile(r"^mutation_jobs:\s*1\s*$")
SCORER_PREFIX = "hotdocs-scorer-"
COVERAGE_PLUGIN_NAME = "hotdocs_scorer_coverage"
LIMIT_PLUGIN_NAME = "hotdocs_scorer_limits"

_KEY_SOURCE = '''
_FILES = [os.path.realpath(p) for p in json.loads(os.environ["HOTDOCS_SCORER_FILES"])]


def _key(item):
    index = _FILES.index(os.path.realpath(str(item.path)))
    return "%d::%s" % (index, item.nodeid.split("::", 1)[1])
'''

COVERAGE_PLUGIN = '''import json
import os
import sys
import time

import pytest
''' + _KEY_SOURCE + '''

_CODE = os.path.realpath(os.environ["HOTDOCS_SCORER_CODE_DIR"]) + os.sep
_OUT = os.environ["HOTDOCS_SCORER_COV_FILE"]
_RELS = {}
_OUTSIDE = set()
_CURRENT = [_OUTSIDE]
_ORDER = []
_LINES = {}
_TIMES = {}


def _rel(filename):
    if filename not in _RELS:
        path = os.path.realpath(filename)
        inside = path.startswith(_CODE) and path.endswith(".py")
        _RELS[filename] = path[len(_CODE):].replace(os.sep, "/") if inside else None
    return _RELS[filename]


def _hit(filename, line):
    rel = _rel(filename)
    if rel is not None:
        _CURRENT[0].add((rel, line))
    return rel


if hasattr(sys, "monitoring"):
    _MON = sys.monitoring
    _TOOL = next(t for t in range(6) if _MON.get_tool(t) is None)
    _MON.use_tool_id(_TOOL, "hotdocs-mutation-coverage")

    def _on_line(code, line):
        if _hit(code.co_filename, line) is None:
            return _MON.DISABLE

    _MON.register_callback(_TOOL, _MON.events.LINE, _on_line)
    _MON.set_events(_TOOL, _MON.events.LINE)
else:
    import threading

    def _local(frame, event, arg):
        if event == "line":
            _hit(frame.f_code.co_filename, frame.f_lineno)
        return _local

    def _global(frame, event, arg):
        if _rel(frame.f_code.co_filename) is not None:
            return _local
        return None

    sys.settrace(_global)
    threading.settrace(_global)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    key = _key(item)
    _ORDER.append(key)
    _CURRENT[0] = _LINES.setdefault(key, set())
    yield
    _CURRENT[0] = _OUTSIDE


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    began = time.perf_counter()
    yield
    _TIMES[_key(item)] = time.perf_counter() - began


def pytest_sessionfinish(session):
    data = {
        "order": _ORDER,
        "times": _TIMES,
        "outside": sorted(_OUTSIDE),
        "lines": {key: sorted(found) for key, found in _LINES.items()},
    }
    with open(_OUT, "w") as handle:
        json.dump(data, handle)
'''

LIMIT_PLUGIN = '''import json
import os
import time

import pytest
''' + _KEY_SOURCE + '''

_CALL = os.environ["HOTDOCS_SCORER_CALL_FILE"]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    stamp = _CALL + ".w"
    with open(stamp, "w") as handle:
        handle.write("%r\\t%s" % (time.time(), _key(item)))
    os.replace(stamp, _CALL)
    yield
    os.remove(_CALL)
'''


@dataclass
class MutationResult:
    mutation_score: float | None
    mutation_error: str | None
    faulty_tests: list = field(default_factory=list)
    faulty_output: dict = field(default_factory=dict)
    mutants: int = 0
    killed: int = 0
    survivors: list = field(default_factory=list)
    shared_sites_skipped: int = 0
    signal_sites_skipped: int = 0
    containment: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class _Stop(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root() -> Path:
    return next(p for p in Path(__file__).resolve().parents if p.name == "gen").parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


def _load_run_environment(repo_root: Path):
    base = repo_root / "gen" / "run-environment"
    if not base.is_dir():
        base = _tool_root() / "gen" / "run-environment"
    return _load("run_environment", base / "run_environment.py")


def _load_adapter(repo_root: Path, kind: str):
    module = "kind_" + kind.replace("-", "_")
    rel = Path("gen") / f"kind-{kind}" / f"{module}.py"
    path = repo_root / rel
    if not path.exists():
        path = _tool_root() / rel
    return _load(module, path)


def _adapter(kind, module, name, *args):
    try:
        return getattr(module, name)(*args)
    except Exception as exc:
        raise _Stop(f"{kind} adapter failed: {type(exc).__name__}: {exc}") from exc


def _py_files(code_dir: Path):
    found = []
    for dirpath, dirnames, filenames in os.walk(code_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.endswith(".py"):
                path = Path(dirpath) / name
                found.append((path.relative_to(code_dir).as_posix(), path))
    return sorted(found)


def _check_language(code_dir: Path):
    for rel, path in _py_files(code_dir):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                    docs.add(id(first.value))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in docs
                and len(node.value) >= 200
                and JS_RE.search(node.value)
                and (";" in node.value or "{" in node.value)
            ):
                raise _Stop(
                    f"javascript in a string at {rel}:{node.lineno}; "
                    "declare it as an asset (specs/architecture/asset-kinds.md)"
                )


def _doc_blocks(text: str, component_id: str) -> dict:
    lines = text.splitlines()
    blocks = {}
    i = 0
    while i < len(lines):
        match = FENCE_RE.match(lines[i].strip())
        i += 1
        if match:
            fence = match.group(1)
            start = i
            while i < len(lines) and lines[i].strip() != fence:
                i += 1
            body = [line.rstrip() for line in lines[start:i]]
            owner = (lines[i + 1:i + 2] or [""])[0].strip()
            if owner != f"Tested by: {component_id}":
                blocks[match.group(2)] = body
    return blocks


def _count(root, max_entries=float("inf"), max_bytes=float("inf")):
    entries = 0
    size = 0
    stack = [str(root)]
    while stack:
        try:
            found = list(os.scandir(stack.pop()))
        except OSError:
            continue
        for entry in found:
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
                size += entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
            entries += 1
            if is_dir:
                stack.append(entry.path)
            if entries > max_entries or size > max_bytes:
                return entries, size
    return entries, size


def _read(path: Path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _tail(output: str, count: int) -> str:
    return "\n".join(output.splitlines()[-count:])


def _passed(run) -> bool:
    return run.reason is None and run.returncode == 0


def _baseline_message(run) -> str:
    if run.reason is not None:
        message = f"mutation baseline timed out in the sandbox after {BASELINE_TIMEOUT} seconds"
    elif run.returncode < 0:
        message = f"mutation baseline killed in the sandbox by signal {-run.returncode}"
    else:
        message = f"mutation baseline failed in the sandbox: pytest exited {run.returncode}"
    if run.output:
        message += "\n" + _tail(run.output, 40)
    return message


class _Run:
    def __init__(self, returncode, reason, load_high, output, duration, added):
        self.returncode = returncode
        self.reason = reason
        self.load_high = load_high
        self.output = output
        self.duration = duration
        self.added = added


class _Job:
    def __init__(self, tmp: Path, slug: str):
        self.tmp = tmp
        self.code_dir = tmp / "gen" / slug
        self.scorer = tmp
        self.snapshot = {}
        self.base = (0, 0)
        self.prefix = []


@dataclass
class _Site:
    kind: str
    module: object
    arg_rel: str
    file_rel: str
    site: object
    description: str
    line_key: tuple | None
    original: bytes | None = None
    applied: bytes | None = None


@dataclass
class _Coverage:
    order: list
    times: dict
    outside: set
    lines: dict


class _Scorer:
    def __init__(self, component_id, repo_root, tests, environment):
        self.component_id = component_id
        self.slug = component_id.removeprefix("comp-")
        self.repo_root = Path(repo_root)
        self.root_real = Path(os.path.realpath(self.repo_root))
        self.tests = list(tests)
        self.left = list(tests)
        self.environment = environment
        self.jobs = []
        self.note = None
        self.faulty = []
        self.faulty_output = {}
        self.sites = []
        self.results = []
        self.shared_skipped = 0
        self.signal_skipped = 0
        self.coverage = None
        self.times = {}
        self.mutant_limit = 2.0
        self.cap = (50000, 2 * 1024 ** 3)

    # -- entry -------------------------------------------------------------

    def score(self) -> MutationResult:
        error = None
        try:
            if self.tests:
                self._score()
        except _Stop as stop:
            error = stop.message
        except Exception as exc:
            error = f"mutation run failed: {type(exc).__name__}: {exc}"
        finally:
            for job in self.jobs:
                shutil.rmtree(job.tmp, ignore_errors=True)
        killed = sum(1 for result in self.results if result is True)
        survivors = [site.description for site, result in zip(self.sites, self.results) if result is False]
        mutants = len(self.sites)
        value = None
        if error is None and self.left:
            value = killed / mutants if mutants else 1.0
        return MutationResult(
            mutation_score=value,
            mutation_error=error,
            faulty_tests=list(self.faulty),
            faulty_output=dict(self.faulty_output),
            mutants=mutants,
            killed=killed,
            survivors=survivors,
            shared_sites_skipped=self.shared_skipped,
            signal_sites_skipped=self.signal_skipped,
            containment=self.note,
        )

    def _score(self):
        self.rene = _load_run_environment(self.repo_root)
        job0 = self._new_job()
        _check_language(job0.code_dir)
        self.cont = self.rene.containment()
        self.note = _get(self.cont, "note")
        job0.prefix = list(_get(self.cont, "prefix")(writable=job0.tmp))

        baseline = self._run_retry(job0, self._targets(job0, self.left), measure=True)
        if not _passed(baseline):
            for test in self.left:
                alone = self._run_retry(job0, self._targets(job0, [test]))
                if not _passed(alone):
                    self.faulty.append(test)
                    self.faulty_output[test] = _tail(alone.output, 20)
            if not self.faulty:
                raise _Stop(_baseline_message(baseline))
            self.left = [test for test in self.left if test not in self.faulty]
            if not self.left:
                return
            baseline = self._run_retry(job0, self._targets(job0, self.left), measure=True)
            if not _passed(baseline):
                raise _Stop(_baseline_message(baseline))
        self.mutant_limit = max(2.0, 10 * baseline.duration)
        added_entries = baseline.added[0] - job0.base[0]
        added_bytes = baseline.added[1] - job0.base[1]
        self.cap = (max(50000, 10 * added_entries), max(2 * 1024 ** 3, 10 * added_bytes))

        self._cover(job0)
        self._list_sites(job0)

        tool = _get(self.cont, "tool")
        wanted = 1 if tool is None or self._jobs_one() else self._env_jobs()
        jobs = [job0]
        for _ in range(min(wanted, len(self.sites)) - 1):
            job = self._new_job()
            job.prefix = list(_get(self.cont, "prefix")(writable=job.tmp))
            jobs.append(job)
        self.results = [None] * len(self.sites)
        self._run_mutants(jobs)

    # -- configuration -----------------------------------------------------

    def _jobs_one(self) -> bool:
        path = self.repo_root / "specs" / "components" / self.slug / "component.md"
        text = path.read_text() if path.is_file() else ""
        inside = False
        for line in text.splitlines():
            if line.strip() == "---":
                if inside:
                    return False
                inside = True
            elif inside and JOBS_RE.match(line.strip()):
                return True
        return False

    @staticmethod
    def _env_jobs() -> int:
        try:
            jobs = int(os.environ.get("HOTDOCS_MUTATION_JOBS", ""))
        except ValueError:
            jobs = 2
        return jobs if jobs > 0 else 2

    # -- sandbox -----------------------------------------------------------

    def _new_job(self) -> _Job:
        job = _Job(Path(tempfile.mkdtemp()), self.slug)
        self.jobs.append(job)
        self._copy_repo(job.tmp)
        job.snapshot = self._snapshot(job.tmp)
        job.scorer = Path(tempfile.mkdtemp(dir=job.tmp, prefix=SCORER_PREFIX))
        (job.scorer / f"{COVERAGE_PLUGIN_NAME}.py").write_text(COVERAGE_PLUGIN)
        (job.scorer / f"{LIMIT_PLUGIN_NAME}.py").write_text(LIMIT_PLUGIN)
        job.base = _count(job.tmp)
        return job

    def _git_list(self):
        git = shutil.which("git") or "/usr/bin/git"
        try:
            proc = subprocess.run(
                [git, "ls-files", "-co", "--exclude-standard", "-z"],
                cwd=self.repo_root,
                capture_output=True,
                stdin=subprocess.DEVNULL,
            )
        except OSError:
            return None
        if proc.returncode != 0:
            return None
        names = proc.stdout.decode("utf-8", "surrogateescape").split("\0")
        return list(dict.fromkeys(name for name in names if name))

    def _copy_entry(self, rel, tmp: Path):
        src = self.repo_root / rel
        dst = tmp / rel
        if src.is_symlink():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(os.readlink(src), dst)
        elif src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def _copy_tree(self, tmp: Path):
        files = []
        total = 0
        for dirpath, dirnames, filenames in os.walk(self.repo_root):
            links = [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS and d not in links]
            for name in filenames + links:
                path = Path(dirpath) / name
                files.append(path)
                total += path.lstat().st_size
        if total > SIZE_LIMIT:
            raise _Stop(f"sandbox copy over 500 MB outside git: {total // MB} MB")
        for path in files:
            self._copy_entry(path.relative_to(self.repo_root), tmp)

    def _copy_repo(self, tmp: Path):
        listed = self._git_list()
        if listed is None:
            self._copy_tree(tmp)
        else:
            for rel in listed:
                self._copy_entry(rel, tmp)
        code_dst = tmp / "gen" / self.slug
        shutil.rmtree(code_dst, ignore_errors=True)
        shutil.copytree(
            self.repo_root / "gen" / self.slug,
            code_dst,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        for test in self.tests:
            rel = self._test_rel(test)
            if rel is not None:
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(os.path.realpath(test), tmp / rel)

    def _test_rel(self, test):
        path = Path(os.path.realpath(test))
        if path.is_relative_to(self.root_real):
            return path.relative_to(self.root_real)
        return None

    def _targets(self, job: _Job, tests) -> list:
        targets = []
        for test in tests:
            rel = self._test_rel(test)
            targets.append(str(test) if rel is None else str(job.tmp / rel))
        return targets

    @staticmethod
    def _snapshot(tmp: Path) -> dict:
        snapshot = {}
        for dirpath, dirnames, filenames in os.walk(tmp):
            links = [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]
            dirnames[:] = [d for d in dirnames if d != "__pycache__" and d not in links]
            for name in dirnames:
                path = os.path.join(dirpath, name)
                st = os.lstat(path)
                snapshot[path] = (st.st_size, st.st_mtime_ns, True)
            for name in filenames + links:
                path = os.path.join(dirpath, name)
                st = os.lstat(path)
                snapshot[path] = (st.st_size, st.st_mtime_ns, False)
        return snapshot

    def _prune(self, job: _Job, directory: str):
        with os.scandir(directory) as found:
            entries = list(found)
        for entry in entries:
            if entry.name == "__pycache__" or (directory == str(job.tmp) and entry.name == job.scorer.name):
                continue
            is_dir = entry.is_dir(follow_symlinks=False)
            if entry.path not in job.snapshot:
                if is_dir:
                    shutil.rmtree(entry.path, ignore_errors=True)
                else:
                    os.unlink(entry.path)
            elif is_dir:
                self._prune(job, entry.path)

    def _write_back(self, job: _Job, path: str):
        src = self.repo_root / os.path.relpath(path, job.tmp)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        elif os.path.lexists(path):
            os.unlink(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if src.is_symlink():
            os.symlink(os.readlink(src), path)
        else:
            shutil.copy2(src, path)
        st = os.lstat(path)
        job.snapshot[path] = (st.st_size, st.st_mtime_ns, False)

    def _restore(self, job: _Job):
        self._prune(job, str(job.tmp))
        for path, (size, mtime, is_dir) in list(job.snapshot.items()):
            try:
                st = os.lstat(path)
            except FileNotFoundError:
                st = None
            if is_dir:
                if st is None:
                    os.makedirs(path, exist_ok=True)
                continue
            if st is None or st.st_size != size or st.st_mtime_ns != mtime:
                self._write_back(job, path)

    # -- runs --------------------------------------------------------------

    def _over_test_limit(self, call_file: Path) -> bool:
        try:
            stamp, key = call_file.read_text().split("\t", 1)
        except OSError:
            return False
        timed = self.times.get(key)
        return timed is not None and time.time() - float(stamp) > max(2.0, 10 * timed)

    def _over_cap(self, job: _Job) -> bool:
        max_entries = job.base[0] + self.cap[0]
        max_bytes = job.base[1] + self.cap[1]
        entries, size = _count(job.tmp, max_entries, max_bytes)
        return entries > max_entries or size > max_bytes

    def _run(self, job, targets, timeout, *, measure=False, plugin=None, args=(), mutant=False) -> _Run:
        run_tmp = tempfile.mkdtemp(dir=job.tmp)
        token = secrets.token_hex(16)
        inherited = os.environ.get("HOTDOCS_RUNS")
        call_file = job.scorer / f"call-{token}"
        out_path = job.scorer / f"out-{token}"
        env = dict(os.environ)
        env.update(_get(self.environment, "env_for")(job.code_dir))
        path_entries = [str(job.code_dir)]
        if plugin is not None:
            path_entries.append(str(job.scorer))
            args = ("-p", plugin, *args)
            env.update({
                "HOTDOCS_SCORER_FILES": json.dumps(self._targets(job, self.left)),
                "HOTDOCS_SCORER_CALL_FILE": str(call_file),
                "HOTDOCS_SCORER_CODE_DIR": str(job.code_dir),
                "HOTDOCS_SCORER_COV_FILE": str(job.scorer / "coverage.json"),
            })
        path_entries.append(str(_get(self.environment, "plugin_dir")))
        env.update({
            "PYTHONPATH": os.pathsep.join(path_entries),
            "TMPDIR": run_tmp,
            "TMP": run_tmp,
            "TEMP": run_tmp,
            "HOTDOCS_CONTAINED": "1",
            "HOTDOCS_RUNS": f"{inherited}:{token}" if inherited else token,
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        command = [
            *job.prefix,
            str(_get(self.environment, "interpreter")),
            "-m",
            "pytest",
            *_get(self.environment, "pytest_args")(),
            "--noconftest",
            "-p",
            "no:cacheprovider",
            *args,
            *targets,
        ]
        start = time.monotonic()
        deadline = start + timeout
        last_count = start
        reason = None
        load_high = False
        duration = 0.0
        with open(out_path, "wb") as out:
            proc = subprocess.Popen(
                command,
                cwd=job.code_dir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                while proc.poll() is None:
                    now = time.monotonic()
                    if now >= deadline or (mutant and self._over_test_limit(call_file)):
                        reason = "limit"
                    elif mutant and now - last_count >= 1.0:
                        last_count = now
                        if self._over_cap(job):
                            reason = "cap"
                    if reason is not None:
                        load_high = os.getloadavg()[0] > os.cpu_count()
                        break
                    time.sleep(0.02)
                duration = time.monotonic() - start
            finally:
                self.rene.kill_tree(proc.pid)
                proc.kill()
                proc.wait()
                self.rene.end_marked(token, proc.pid)
        added = _count(job.tmp) if measure else None
        shutil.rmtree(run_tmp, ignore_errors=True)
        output = out_path.read_text(errors="replace")
        out_path.unlink()
        call_file.unlink(missing_ok=True)
        self._restore(job)
        return _Run(proc.returncode, reason, load_high, output, duration, added)

    def _run_retry(self, job, targets, measure=False) -> _Run:
        run = self._run(job, targets, BASELINE_TIMEOUT, measure=measure)
        if run.reason is None and run.returncode < 0:
            run = self._run(job, targets, BASELINE_TIMEOUT, measure=measure)
        return run

    # -- coverage and sites ------------------------------------------------

    def _cover(self, job: _Job):
        cov_file = job.scorer / "coverage.json"
        run = self._run(job, self._targets(job, self.left), BASELINE_TIMEOUT, plugin=COVERAGE_PLUGIN_NAME)
        if _passed(run) and cov_file.is_file():
            data = json.loads(cov_file.read_text())
            if data["order"]:
                self.coverage = _Coverage(
                    order=data["order"],
                    times=data["times"],
                    outside={tuple(item) for item in data["outside"]},
                    lines={key: {tuple(item) for item in found} for key, found in data["lines"].items()},
                )
                self.times = data["times"]

    def _shared_blocks(self) -> dict:
        library = self.repo_root / "specs" / "components" / self.slug / "interface" / "library.md"
        text = library.read_text() if library.is_file() else ""
        blocks = {}
        for line in text.splitlines():
            if line.startswith("Implements:"):
                for doc in line[len("Implements:"):].split(","):
                    path = self.repo_root / doc.strip().strip("`")
                    if path.is_file():
                        blocks.update(_doc_blocks(path.read_text(), self.component_id))
        return blocks

    def _shared_ranges(self, code_dir: Path) -> dict:
        blocks = self._shared_blocks()
        ranges = {}
        for rel, path in _py_files(code_dir):
            lines = path.read_text().splitlines()
            for i, line in enumerate(lines):
                match = BEGIN_RE.fullmatch(line.rstrip())
                if match and match.group(1) in blocks:
                    name = match.group(1)
                    end = f"# hotdocs-shared end {name}"
                    j = next((k for k in range(i + 1, len(lines)) if lines[k].rstrip() == end), None)
                    if j is not None and [text.rstrip() for text in lines[i + 1:j]] == blocks[name]:
                        ranges.setdefault(rel, []).append((i + 1, j + 1))
        return ranges

    def _list_sites(self, job: _Job):
        python = _load_adapter(self.repo_root, "python")
        raw = _adapter("python", python, "strength_sites", job.code_dir)
        shared = self._shared_ranges(job.code_dir)
        contained = _get(self.cont, "contained")
        signalling = functools.cache(lambda rel: set(self.rene.signalling_lines(job.code_dir / rel)))
        for site in raw:
            description = _get(site, "description")
            match = SITE_RE.match(description)
            rel, line = match.group(1), int(match.group(2))
            if any(first <= line <= last for first, last in shared.get(rel, [])):
                self.shared_skipped += 1
            elif not contained and line in signalling(rel):
                self.signal_skipped += 1
            else:
                self.sites.append(_Site("python", python, "", rel, site, description, (rel, line)))
        for asset in list(_get(self.environment, "assets"))[1:]:
            kind = _get(asset, "kind")
            path = _get(asset, "path")
            module = _load_adapter(self.repo_root, kind)
            for site in _adapter(kind, module, "strength_sites", job.code_dir / path):
                self.sites.append(_Site(kind, module, path, path, site, _get(site, "description"), None))

    # -- mutants -----------------------------------------------------------

    def _plan(self, job: _Job, site: _Site) -> list:
        targets = self._targets(job, self.left)
        cov = self.coverage
        if cov is None or site.line_key is None:
            return [targets]
        every = site.line_key in cov.outside
        cover = sorted(
            (key for key in cov.order if every or site.line_key in cov.lines[key]),
            key=lambda key: (cov.times.get(key, 0.0), key),
        )
        chosen = set(cover)
        rest = [key for key in cov.order if key not in chosen]

        def target(key):
            index, name = key.split("::", 1)
            return f"{targets[int(index)]}::{name}"

        return [[target(key) for key in group] for group in (cover, rest) if group]

    def _apply(self, job: _Job, site: _Site):
        _adapter(site.kind, site.module, "apply_site", job.code_dir / site.arg_rel, site.site)

    def _mutant(self, job: _Job, site: _Site, rerun: bool):
        check = job.code_dir / site.file_rel
        deadline = time.monotonic() + self.mutant_limit
        for targets in self._plan(job, site):
            if site.applied is None:
                site.original = _read(check)
                self._apply(job, site)
                site.applied = _read(check)
            else:
                self._apply(job, site)
            if _read(check) != site.applied or site.applied == site.original:
                raise _Stop(f"mutant not in place before a run: {site.description}")
            run = self._run(
                job,
                targets,
                deadline - time.monotonic(),
                plugin=LIMIT_PLUGIN_NAME,
                args=("-x",),
                mutant=True,
            )
            if run.reason == "cap":
                return True
            if run.reason is not None:
                return None if run.load_high and not rerun else True
            if run.returncode != 0:
                return True
        return False

    def _run_mutants(self, jobs: list):
        pending = queue.Queue()
        for index in range(len(self.sites)):
            pending.put(index)
        deferred = []
        failures = []

        def work(job):
            while not failures:
                try:
                    index = pending.get_nowait()
                except queue.Empty:
                    return
                try:
                    outcome = self._mutant(job, self.sites[index], rerun=False)
                except Exception as exc:
                    failures.append(exc)
                    return
                if outcome is None:
                    deferred.append(index)
                else:
                    self.results[index] = outcome

        threads = [threading.Thread(target=work, args=(job,)) for job in jobs]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if failures:
            raise failures[0]
        for index in sorted(deferred):
            self.results[index] = self._mutant(jobs[0], self.sites[index], rerun=True)


def score(component_id: str, repo_root: Path, tests: list[str], environment) -> MutationResult:
    """Score `component_id`'s passing tests against mutants of its code."""
    return _Scorer(component_id, repo_root, tests, environment).score()
