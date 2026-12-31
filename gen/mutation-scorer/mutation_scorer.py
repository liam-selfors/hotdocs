"""Mutation scorer: how strong a component's passing tests are.

Copies the repo into a sandbox, applies one small wrong change at a time to
the component's Python code and to each declared asset, and reports the
share of those mutants the tests catch.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

BASELINE_TIMEOUT = 300
_MB = 1024 * 1024
_SANDBOX_LIMIT = 500 * _MB
_OWN_DIR = ".hotdocs-mutation-scorer"
_SKIP_DIRS = {".git", ".hotdocs", ".venv", "node_modules", "__pycache__"}
_JS = re.compile(r"\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s")
_SITE = re.compile(r"^(.*?):(\d+):")
_SHARED_INFO = re.compile(r"^python shared=([a-z][a-z0-9]*(?:-[a-z0-9]+)*)$")
_BEGIN = "# hotdocs-shared begin "
_END = "# hotdocs-shared end "
_EXTRA = {
    "baseline": [],
    "faulty": [],
    "coverage": ["-p", "hotdocs_mutation_coverage"],
    "mutant": ["-x", "-p", "hotdocs_mutation_limit"],
}

_PLUGIN_COMMON = '''import json
import os
import time

import pytest

_BASE = os.path.realpath(os.environ["HOTDOCS_MUTATION_BASE"])


def _key(item):
    path = getattr(item, "path", None)
    if path is None:
        path = item.fspath
    rel = os.path.relpath(os.path.realpath(str(path)), _BASE)
    nodeid = item.nodeid
    if "::" in nodeid:
        return rel + "::" + nodeid.split("::", 1)[1]
    return rel
'''

_COVERAGE_PLUGIN = _PLUGIN_COMMON + '''
import sys

_CODE = os.path.realpath(os.environ["HOTDOCS_MUTATION_CODE"])
_OUT = os.environ["HOTDOCS_MUTATION_COVERAGE"]
_PREFIX = _CODE + os.sep
_FILES = dict()
_STATE = [None]
_LINES = dict()
_TIMES = dict()
_ORDER = []


def _rel(filename):
    if filename in _FILES:
        return _FILES[filename]
    rel = None
    if filename and not filename.startswith("<"):
        real = os.path.realpath(filename)
        if real.startswith(_PREFIX) and real.endswith(".py"):
            rel = os.path.relpath(real, _CODE).replace(os.sep, "/")
    _FILES[filename] = rel
    return rel


def _record(filename, line):
    rel = _rel(filename)
    if rel is not None:
        _LINES.setdefault(_STATE[0], set()).add((rel, line))


def _noop():
    return None


_restart = _noop
_monitoring = getattr(sys, "monitoring", None)
_tool = None
if _monitoring is not None:
    for _candidate in (3, 4, 5):
        if _monitoring.get_tool(_candidate) is None:
            _tool = _candidate
            break
if _tool is not None:
    _monitoring.use_tool_id(_tool, "hotdocs-mutation-coverage")

    def _on_line(code, line):
        _record(code.co_filename, line)
        return _monitoring.DISABLE

    _monitoring.register_callback(_tool, _monitoring.events.LINE, _on_line)
    _monitoring.set_events(_tool, _monitoring.events.LINE)
    _restart = _monitoring.restart_events
else:
    import threading

    def _local(frame, event, arg):
        if event == "line":
            _record(frame.f_code.co_filename, frame.f_lineno)
        return _local

    def _global(frame, event, arg):
        if _rel(frame.f_code.co_filename) is None:
            return None
        return _local

    sys.settrace(_global)
    threading.settrace(_global)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    key = _key(item)
    if key not in _ORDER:
        _ORDER.append(key)
    _STATE[0] = key
    _restart()
    yield
    _STATE[0] = None
    _restart()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    start = time.perf_counter()
    yield
    _TIMES[_key(item)] = time.perf_counter() - start


def pytest_sessionfinish(session, exitstatus):
    data = dict(
        order=_ORDER,
        times=_TIMES,
        outside=sorted(_LINES.get(None, set())),
        lines=dict((k, sorted(v)) for k, v in _LINES.items() if k is not None),
    )
    with open(_OUT, "w") as handle:
        json.dump(data, handle)
'''

_LIMIT_PLUGIN = _PLUGIN_COMMON + '''
_FILE = os.environ["HOTDOCS_MUTATION_LIMIT"]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    pending = _FILE + ".tmp"
    with open(pending, "w") as handle:
        json.dump([_key(item), time.time()], handle)
    os.replace(pending, _FILE)
    yield
    try:
        os.remove(_FILE)
    except OSError:
        pass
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
        return {
            "mutation_score": self.mutation_score,
            "mutation_error": self.mutation_error,
            "faulty_tests": list(self.faulty_tests),
            "faulty_output": dict(self.faulty_output),
            "mutants": self.mutants,
            "killed": self.killed,
            "survivors": list(self.survivors),
            "shared_sites_skipped": self.shared_sites_skipped,
            "signal_sites_skipped": self.signal_sites_skipped,
            "containment": self.containment,
        }


class _Failure(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _locate(repo_root: Path, rel: str) -> Path:
    own = repo_root / rel
    return own if own.is_file() else _tool_root() / rel


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _tail(text: str, n: int) -> str:
    return "\n".join(text.splitlines()[-n:])


def _read(path):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def _kind(st) -> str:
    if stat.S_ISDIR(st.st_mode):
        return "d"
    if stat.S_ISLNK(st.st_mode):
        return "l"
    return "f"


def _entry(full: str):
    st = os.lstat(full)
    kind = _kind(st)
    target = os.readlink(full) if kind == "l" else None
    return (kind, st.st_size, st.st_mtime_ns, target)


def _remove(full: str, st) -> None:
    if stat.S_ISDIR(st.st_mode):
        shutil.rmtree(full)
    else:
        os.unlink(full)


def _kept(here: str, name: str) -> bool:
    return name != "__pycache__" and not (here == "." and name == _OWN_DIR)


def _count(root: str, max_entries=None, max_bytes=None):
    entries = 0
    size = 0
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            iterator = os.scandir(current)
        except OSError:
            continue
        with iterator:
            for item in iterator:
                entries += 1
                try:
                    if item.is_dir(follow_symlinks=False):
                        stack.append(item.path)
                    else:
                        size += item.stat(follow_symlinks=False).st_size
                except OSError:
                    pass
                if max_entries is not None and (entries > max_entries or size > max_bytes):
                    return entries, size, True
    return entries, size, False


def _git_files(repo_root: str):
    git = shutil.which("git") or "/usr/bin/git"
    try:
        proc = subprocess.run(
            [git, "ls-files", "-co", "--exclude-standard", "-z"],
            cwd=repo_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return [os.fsdecode(p) for p in proc.stdout.split(b"\0") if p]


def _walk_files(repo_root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for name in filenames:
            found.append(os.path.relpath(os.path.join(dirpath, name), repo_root))
    return found


def _copy_repo(repo_root: str, dest: str) -> None:
    listed = _git_files(repo_root)
    if listed is None:
        listed = _walk_files(repo_root)
        total = sum(os.lstat(os.path.join(repo_root, rel)).st_size for rel in listed)
        if total > _SANDBOX_LIMIT:
            raise _Failure(f"sandbox copy over 500 MB outside git: {total // _MB} MB")
    for rel in listed:
        src = os.path.join(repo_root, rel)
        dst = os.path.join(dest, rel)
        if os.path.islink(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.symlink(os.readlink(src), dst)
        elif os.path.isfile(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)


def _in_sandbox(test: str, repo_root: str, tmp: str) -> str:
    try:
        rel = Path(test).relative_to(repo_root)
    except ValueError:
        return test
    return os.path.join(tmp, str(rel))


def _py_files(code_dir: str):
    found = []
    for dirpath, dirnames, filenames in os.walk(code_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.endswith(".py"):
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, code_dir).replace(os.sep, "/")
                found.append((rel, full))
    found.sort(key=lambda pair: pair[0])
    return found


def _javascript_error(code_dir: str):
    for rel, full in _py_files(code_dir):
        try:
            tree = ast.parse(_read(full) or b"")
        except (SyntaxError, ValueError):
            continue
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                    docstrings.add(id(first.value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                value = node.value
                if len(value) >= 200 and _JS.search(value) and (";" in value or "{" in value):
                    return (
                        f"javascript in a string at {rel}:{node.lineno}; "
                        "declare it as an asset (specs/architecture/asset-kinds.md)"
                    )
    return None


def _shared_blocks(repo_root: Path, slug: str, component_id: str) -> dict:
    library = repo_root / "specs" / "components" / slug / "interface" / "library.md"
    try:
        text = library.read_text(encoding="utf-8")
    except OSError:
        return {}
    documents = []
    for line in text.splitlines():
        if line.startswith("Implements:"):
            documents = re.findall(r"`([^`]+)`", line)
            break
    blocks = {}
    for document in documents:
        try:
            lines = (repo_root / document).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        i = 0
        while i < len(lines):
            opening = lines[i].strip()
            if not opening.startswith("```"):
                i += 1
                continue
            match = _SHARED_INFO.match(opening[3:].strip())
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            if match:
                after = lines[j + 1].strip() if j + 1 < len(lines) else ""
                owner = after[len("Tested by: "):] if after.startswith("Tested by: ") else None
                if owner != component_id:
                    blocks[match.group(1)] = [line.rstrip() for line in lines[i + 1:j]]
            i = j + 1
    return blocks


def _shared_ranges(code_dir: str, blocks: dict) -> dict:
    ranges = {}
    for rel, full in _py_files(code_dir):
        lines = Path(full).read_text(encoding="utf-8", errors="replace").splitlines()
        for i, line in enumerate(lines):
            text = line.rstrip()
            if not text.startswith(_BEGIN):
                continue
            name = text[len(_BEGIN):]
            block = blocks.get(name)
            if block is None:
                continue
            end = _END + name
            for j in range(i + 1, len(lines)):
                if lines[j].rstrip() == end:
                    if [x.rstrip() for x in lines[i + 1:j]] == block:
                        ranges.setdefault(rel, []).append((i + 1, j + 1))
                    break
    return ranges


def _mutation_jobs_one(repo_root: Path, slug: str) -> bool:
    try:
        text = (repo_root / "specs" / "components" / slug / "component.md").read_text(encoding="utf-8")
    except OSError:
        return False
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        if key.strip() == "mutation_jobs" and value.strip() == "1":
            return True
    return False


def _jobs_from_env() -> int:
    try:
        jobs = int(os.environ.get("HOTDOCS_MUTATION_JOBS", "").strip())
    except ValueError:
        return 2
    return jobs if jobs >= 1 else 2


def _baseline_message(run) -> str:
    if run.reason == "timeout":
        head = f"mutation baseline timed out in the sandbox after {BASELINE_TIMEOUT} seconds"
    elif run.rc < 0:
        head = f"mutation baseline killed in the sandbox by signal {-run.rc}"
    else:
        head = f"mutation baseline failed in the sandbox: pytest exited {run.rc}"
    return head + ("\n" + _tail(run.output, 40) if run.output else "")


class _Coverage:
    def __init__(self, data):
        self.order = list(data["order"])
        self.times = dict(data["times"])
        self.outside = {tuple(x) for x in data["outside"]}
        self.lines = {k: {tuple(x) for x in v} for k, v in data["lines"].items()}


def _read_coverage(path: str):
    try:
        with open(path) as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not data["order"]:
        return None
    return _Coverage(data)


class _Run:
    def __init__(self, rc, reason, duration, output, overloaded, added):
        self.rc = rc
        self.reason = reason
        self.duration = duration
        self.output = output
        self.overloaded = overloaded
        self.added = added

    @property
    def passed(self) -> bool:
        return self.reason is None and self.rc == 0


class _Job:
    def __init__(self, repo_root: str, slug: str):
        self.repo_root = repo_root
        self.slug = slug
        self.tmp = tempfile.mkdtemp()
        self.real = os.path.realpath(self.tmp)
        self.code = os.path.join(self.tmp, "gen", slug)
        self.scorer = os.path.join(self.tmp, _OWN_DIR)
        self.coverage = os.path.join(self.scorer, "coverage.json")
        self.tests = []
        self.snapshot = {}
        self.order = []
        self.base = (0, 0)
        self.prefix = []

    def build(self, tests) -> None:
        _copy_repo(self.repo_root, self.tmp)
        shutil.rmtree(self.code, ignore_errors=True)
        shutil.copytree(
            os.path.join(self.repo_root, "gen", self.slug),
            self.code,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self.tests = [_in_sandbox(t, self.repo_root, self.tmp) for t in tests]
        os.makedirs(self.scorer)
        Path(self.scorer, "hotdocs_mutation_coverage.py").write_text(_COVERAGE_PLUGIN)
        Path(self.scorer, "hotdocs_mutation_limit.py").write_text(_LIMIT_PLUGIN)
        self._take_snapshot()
        entries, size, _ = _count(self.tmp)
        self.base = (entries, size)

    def _take_snapshot(self) -> None:
        snapshot = {}
        for dirpath, dirnames, filenames in os.walk(self.tmp):
            here = os.path.relpath(dirpath, self.tmp)
            dirnames[:] = [n for n in dirnames if _kept(here, n)]
            for name in dirnames + [n for n in filenames if _kept(here, n)]:
                rel = os.path.normpath(os.path.join(here, name))
                snapshot[rel] = _entry(os.path.join(self.tmp, rel))
        self.snapshot = snapshot
        self.order = sorted(snapshot)

    def restore(self) -> None:
        snapshot = self.snapshot
        for dirpath, dirnames, filenames in os.walk(self.tmp):
            here = os.path.relpath(dirpath, self.tmp)
            keep = []
            for name in dirnames + filenames:
                if not _kept(here, name):
                    continue
                rel = os.path.normpath(os.path.join(here, name))
                full = os.path.join(self.tmp, rel)
                st = os.lstat(full)
                entry = snapshot.get(rel)
                if entry is None or entry[0] != _kind(st):
                    _remove(full, st)
                elif entry[0] == "d":
                    keep.append(name)
            dirnames[:] = keep
        for rel in self.order:
            entry = snapshot[rel]
            full = os.path.join(self.tmp, rel)
            try:
                st = os.lstat(full)
            except FileNotFoundError:
                st = None
            if st is not None and _kind(st) == entry[0] and (
                entry[0] == "d" or (st.st_size == entry[1] and st.st_mtime_ns == entry[2])
            ):
                continue
            if st is not None:
                _remove(full, st)
            if entry[0] == "d":
                os.makedirs(full, exist_ok=True)
                continue
            if entry[0] == "l":
                os.symlink(entry[3], full)
            else:
                shutil.copyfile(os.path.join(self.repo_root, rel), full)
            snapshot[rel] = _entry(full)


class _Mutant:
    def __init__(self, kind, adapter, site, description, rel, line):
        self.kind = kind
        self.adapter = adapter
        self.site = site
        self.description = description
        self.rel = rel
        self.line = line
        self.original = None
        self.expected = None

    def path(self, job: _Job) -> str:
        return os.path.join(job.code, self.rel)

    def apply(self, job: _Job) -> None:
        target = job.code if self.line is not None else self.path(job)
        first = self.expected is None
        if first:
            self.original = _read(self.path(job))
        try:
            self.adapter.apply_site(Path(target), self.site)
        except Exception as exc:
            raise _Failure(f"{self.kind} adapter failed: {type(exc).__name__}: {exc}")
        if first:
            self.expected = _read(self.path(job))

    def check(self, job: _Job) -> None:
        current = _read(self.path(job))
        if current != self.expected or current == self.original:
            raise _Failure(f"mutant not in place before a run: {self.description}")


class _Scorer:
    def __init__(self, component_id, repo_root, tests, environment):
        self.component_id = component_id
        self.slug = component_id.removeprefix("comp-")
        self.repo_root = repo_root
        self.tests = tests
        self.environment = environment
        self.jobs = []
        self.faulty = []
        self.faulty_output = {}
        self.shared = 0
        self.signal = 0
        self.note = None
        self.stop = threading.Event()
        self.cov = None
        self.limits = {}
        self.limit = 2.0
        self.cap_entries = 0
        self.cap_bytes = 0
        self.adapters = {}

    def result(self, score, error, mutants=0, killed=0, survivors=()):
        return MutationResult(
            mutation_score=score,
            mutation_error=error,
            faulty_tests=list(self.faulty),
            faulty_output=dict(self.faulty_output),
            mutants=mutants,
            killed=killed,
            survivors=list(survivors),
            shared_sites_skipped=self.shared,
            signal_sites_skipped=self.signal,
            containment=self.note,
        )

    def cleanup(self) -> None:
        for job in self.jobs:
            shutil.rmtree(job.tmp, ignore_errors=True)

    def _new_job(self) -> _Job:
        job = _Job(str(self.repo_root), self.slug)
        self.jobs.append(job)
        job.build(self.tests)
        job.prefix = list(_get(self.cont, "prefix")(writable=Path(job.tmp)))
        return job

    def _adapter(self, kind: str):
        if kind not in self.adapters:
            module = kind.replace("-", "_")
            path = _locate(self.repo_root, f"gen/kind-{kind}/kind_{module}.py")
            self.adapters[kind] = _load_module(path, f"_mutation_scorer_kind_{module}")
        return self.adapters[kind]

    def _sites(self, kind: str, asset_file: Path):
        try:
            adapter = self._adapter(kind)
            return adapter, list(adapter.strength_sites(asset_file))
        except Exception as exc:
            raise _Failure(f"{kind} adapter failed: {type(exc).__name__}: {exc}")

    def run(self) -> MutationResult:
        self.env_mod = _load_module(
            _locate(self.repo_root, "gen/run-environment/run_environment.py"),
            "_mutation_scorer_run_environment",
        )
        self.cont = self.env_mod.containment()
        self.note = _get(self.cont, "note")
        env = self.environment
        self.interpreter = str(_get(env, "interpreter"))
        self.plugin_dir = str(_get(env, "plugin_dir"))
        self.pytest_args = list(_get(env, "pytest_args")())
        self.env_for = _get(env, "env_for")

        wanted = 1
        if _get(self.cont, "tool") is not None and not _mutation_jobs_one(self.repo_root, self.slug):
            wanted = _jobs_from_env()

        first = self._new_job()
        error = _javascript_error(first.code)
        if error:
            raise _Failure(error)

        positions = list(range(len(self.tests)))
        baseline = self._retry(first, [first.tests[i] for i in positions], "baseline")
        if not baseline.passed:
            failed = set()
            for i in positions:
                alone = self._retry(first, [first.tests[i]], "faulty")
                if not alone.passed:
                    failed.add(i)
                    self.faulty.append(self.tests[i])
                    self.faulty_output[self.tests[i]] = _tail(alone.output, 20)
            if not failed:
                raise _Failure(_baseline_message(baseline))
            positions = [i for i in positions if i not in failed]
            if not positions:
                return self.result(None, None)
            baseline = self._retry(first, [first.tests[i] for i in positions], "baseline")
            if not baseline.passed:
                raise _Failure(_baseline_message(baseline))
        self.positions = positions
        self.limit = max(2.0, 10 * baseline.duration)
        self.cap_entries = max(50000, 10 * baseline.added[0])
        self.cap_bytes = max(2 * 1024 ** 3, 10 * baseline.added[1])

        coverage = self._run(first, self._all_tests(first), BASELINE_TIMEOUT, "coverage")
        if coverage.passed:
            self.cov = _read_coverage(first.coverage)
        self.limits = self.cov.times if self.cov is not None else {}

        mutants = self._mutants(first)
        if not mutants:
            return self.result(1.0, None)

        workers = [first] + [self._new_job() for _ in range(min(wanted, len(mutants)) - 1)]
        outcomes = self._run_parallel(workers, mutants)
        for i, mutant in enumerate(mutants):
            if outcomes[i] == "defer":
                outcomes[i] = self._mutant(first, mutant, True)
        killed = sum(1 for o in outcomes if o == "killed")
        survivors = [m.description for m, o in zip(mutants, outcomes) if o == "survived"]
        return self.result(killed / len(mutants), None, len(mutants), killed, survivors)

    def _all_tests(self, job: _Job) -> list:
        return [job.tests[i] for i in self.positions]

    def _mutants(self, first: _Job) -> list:
        mutants = []
        adapter, sites = self._sites("python", Path(first.code))
        ranges = _shared_ranges(first.code, _shared_blocks(self.repo_root, self.slug, self.component_id))
        contained = _get(self.cont, "contained")
        signal_lines = {}
        for site in sites:
            description = str(_get(site, "description"))
            match = _SITE.match(description)
            rel, line = match.group(1), int(match.group(2))
            if any(a <= line <= b for a, b in ranges.get(rel, ())):
                self.shared += 1
                continue
            if not contained:
                if rel not in signal_lines:
                    signal_lines[rel] = set(self.env_mod.signalling_lines(Path(first.code) / rel))
                if line in signal_lines[rel]:
                    self.signal += 1
                    continue
            mutants.append(_Mutant("python", adapter, site, description, rel, line))
        for asset in list(_get(self.environment, "assets"))[1:]:
            kind = str(_get(asset, "kind"))
            path = str(_get(asset, "path"))
            adapter, sites = self._sites(kind, Path(first.code) / path)
            for site in sites:
                mutants.append(_Mutant(kind, adapter, site, str(_get(site, "description")), path, None))
        return mutants

    def _plan(self, job: _Job, mutant: _Mutant) -> list:
        cov = self.cov
        if cov is None or mutant.line is None:
            return [self._all_tests(job)]
        spot = (mutant.rel, mutant.line)
        covering = [k for k in cov.order if spot in cov.outside or spot in cov.lines.get(k, ())]
        covering.sort(key=lambda k: (cov.times.get(k, 0.0), k))
        chosen = set(covering)
        rest = [k for k in cov.order if k not in chosen]
        return [self._targets(job, keys) for keys in (covering, rest) if keys]

    def _targets(self, job: _Job, keys) -> list:
        targets = []
        for key in keys:
            path, sep, rest = key.partition("::")
            targets.append(os.path.normpath(os.path.join(job.real, path)) + sep + rest)
        return targets

    def _mutant(self, job: _Job, mutant: _Mutant, lone: bool):
        remaining = self.limit
        for targets in self._plan(job, mutant):
            if self.stop.is_set():
                return None
            mutant.apply(job)
            mutant.check(job)
            run = self._run(job, targets, remaining, "mutant")
            remaining -= run.duration
            if run.reason == "stopped":
                return None
            if run.reason == "cap":
                return "killed"
            if run.reason is not None:
                return "defer" if run.overloaded and not lone else "killed"
            if run.rc != 0:
                return "killed"
        return "survived"

    def _run_parallel(self, workers, mutants) -> list:
        outcomes = [None] * len(mutants)
        errors = {}
        cursor = [len(workers)]
        lock = threading.Lock()

        def work(job, index):
            while index < len(mutants) and not self.stop.is_set():
                try:
                    outcomes[index] = self._mutant(job, mutants[index], False)
                except _Failure as failure:
                    errors[index] = failure.message
                    self.stop.set()
                    return
                except Exception as exc:
                    errors[index] = f"mutation run failed: {type(exc).__name__}: {exc}"
                    self.stop.set()
                    return
                with lock:
                    index = cursor[0]
                    cursor[0] += 1

        threads = [threading.Thread(target=work, args=(job, i)) for i, job in enumerate(workers)]
        for thread in threads:
            thread.start()
        try:
            for thread in threads:
                while thread.is_alive():
                    thread.join(0.1)
        except BaseException:
            self.stop.set()
            for thread in threads:
                thread.join()
            raise
        if errors:
            raise _Failure(errors[min(errors)])
        return outcomes

    def _retry(self, job: _Job, targets, kind: str) -> _Run:
        run = self._run(job, targets, BASELINE_TIMEOUT, kind)
        if run.reason is None and run.rc < 0:
            run = self._run(job, targets, BASELINE_TIMEOUT, kind)
        return run

    def _over_test_limit(self, limit_file: str) -> bool:
        try:
            with open(limit_file) as handle:
                key, started = json.load(handle)
        except (OSError, ValueError):
            return False
        own = self.limits.get(key)
        return own is not None and time.time() - started > max(2.0, 10 * own)

    def _over_cap(self, job: _Job) -> bool:
        return _count(job.tmp, job.base[0] + self.cap_entries, job.base[1] + self.cap_bytes)[2]

    def _run(self, job: _Job, targets, timeout: float, kind: str) -> _Run:
        mutant = kind == "mutant"
        token = secrets.token_hex(16)
        run_tmp = tempfile.mkdtemp(dir=job.tmp)
        output = os.path.join(job.scorer, f"output-{token}.txt")
        limit_file = os.path.join(job.scorer, f"limit-{token}.json")
        env = dict(os.environ)
        env.update(self.env_for(Path(job.code)))
        if _EXTRA[kind]:
            pythonpath = [job.code, job.scorer, self.plugin_dir]
        else:
            pythonpath = [job.code, self.plugin_dir]
        inherited = os.environ.get("HOTDOCS_RUNS")
        env["PYTHONPATH"] = os.pathsep.join(pythonpath)
        env["HOTDOCS_CONTAINED"] = "1"
        env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
        env["TMPDIR"] = run_tmp
        env["TMP"] = run_tmp
        env["TEMP"] = run_tmp
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["HOTDOCS_MUTATION_BASE"] = job.tmp
        env["HOTDOCS_MUTATION_CODE"] = job.code
        env["HOTDOCS_MUTATION_COVERAGE"] = job.coverage
        env["HOTDOCS_MUTATION_LIMIT"] = limit_file
        command = [
            *job.prefix, self.interpreter, "-m", "pytest", *self.pytest_args,
            "--noconftest", *_EXTRA[kind], *targets,
        ]
        proc = None
        reason = None
        overloaded = False
        counted = (0, 0, False)
        start = time.monotonic()
        try:
            with open(output, "wb") as handle:
                proc = subprocess.Popen(
                    command,
                    cwd=job.code,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            check_at = start + 1.0
            while proc.poll() is None:
                now = time.monotonic()
                if self.stop.is_set():
                    reason = "stopped"
                elif now - start >= timeout:
                    reason = "timeout"
                elif mutant and self._over_test_limit(limit_file):
                    reason = "limit"
                elif mutant and now >= check_at:
                    check_at = now + 1.0
                    if self._over_cap(job):
                        reason = "cap"
                if reason is not None:
                    if mutant and reason in ("timeout", "limit"):
                        overloaded = os.getloadavg()[0] > os.cpu_count()
                    break
                time.sleep(0.02)
            duration = time.monotonic() - start
        finally:
            if proc is not None:
                if proc.poll() is None:
                    self.env_mod.kill_tree(proc.pid)
                    proc.wait()
                self.env_mod.end_marked(token, proc.pid)
            if kind == "baseline":
                counted = _count(job.tmp)
            shutil.rmtree(run_tmp, ignore_errors=True)
            job.restore()
        text = (_read(output) or b"").decode("utf-8", "replace")
        os.unlink(output)
        added = (max(0, counted[0] - job.base[0]), max(0, counted[1] - job.base[1]))
        return _Run(proc.returncode, reason, duration, text, overloaded, added)


def score(component_id: str, repo_root: Path, tests: list[str], environment) -> MutationResult:
    tests = [str(t) for t in tests]
    if not tests:
        return MutationResult(None, None, [], {}, 0, 0, [], 0, 0, None)
    scorer = _Scorer(component_id, Path(os.path.abspath(repo_root)), tests, environment)
    try:
        return scorer.run()
    except _Failure as failure:
        return scorer.result(None, failure.message)
    except Exception as exc:
        return scorer.result(None, f"mutation run failed: {type(exc).__name__}: {exc}")
    finally:
        scorer.cleanup()
