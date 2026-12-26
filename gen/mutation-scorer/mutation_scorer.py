"""Mutation scorer: how strong a component's passing tests are.

Copies the repo into a sandbox per job, runs a baseline, finds faulty tests
when it fails, records coverage, then applies every strength site alone and
reports the share of mutants the tests kill
(`specs/architecture/mutation-runs.md`).
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import suppress
from dataclasses import asdict, dataclass
from pathlib import Path

BASELINE_TIMEOUT = 300
_MB = 1024 * 1024
_COPY_LIMIT = 500 * _MB
_EXCLUDED_DIRS = {".git", ".hotdocs", ".venv", "node_modules", "__pycache__"}
_JS = re.compile(r"\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s")
_SITE_LINE = re.compile(r"^(.+?):(\d+):")
_SHARED_FENCE = re.compile(r"```python shared=([a-z][a-z0-9]*(?:-[a-z0-9]+)*)")
_BEGIN = re.compile(r"# hotdocs-shared begin (\S+)")
_MUTATION_JOBS_ONE = re.compile(r"mutation_jobs:\s*1")

_COVERAGE_PLUGIN = r'''
import json
import os
import sys
import time

import pytest

_ROOT = os.path.realpath(os.environ["HOTDOCS_SCORER_ROOT"])
_OUT = os.environ["HOTDOCS_SCORER_COVERAGE_OUT"]
_names = {}
_outside = set()
_bucket = [_outside]
_tests = []


def _rel(filename):
    if filename not in _names:
        real = os.path.realpath(filename)
        inside = real.endswith(".py") and real.startswith(_ROOT + os.sep)
        _names[filename] = os.path.relpath(real, _ROOT).replace(os.sep, "/") if inside else None
    return _names[filename]


def _key(item):
    return str(item.path) + "::" + item.nodeid.split("::", 1)[-1]


_monitoring = getattr(sys, "monitoring", None)
if _monitoring is not None:
    for _tool in range(6):
        if _monitoring.get_tool(_tool) is None:
            break
    _monitoring.use_tool_id(_tool, "hotdocs-mutation-coverage")

    def _line(code, line):
        rel = _rel(code.co_filename)
        if rel is not None:
            _bucket[0].add((rel, line))
        return _monitoring.DISABLE

    _monitoring.register_callback(_tool, _monitoring.events.LINE, _line)
    _monitoring.set_events(_tool, _monitoring.events.LINE)
    _restart = _monitoring.restart_events
else:
    import threading

    def _local(frame, event, arg):
        if event == "line":
            _bucket[0].add((_rel(frame.f_code.co_filename), frame.f_lineno))
        return _local

    def _trace(frame, event, arg):
        if _rel(frame.f_code.co_filename) is not None:
            return _local
        return None

    sys.settrace(_trace)
    threading.settrace(_trace)

    def _restart():
        pass


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    lines = set()
    _bucket[0] = lines
    _restart()
    started = time.perf_counter()
    yield
    duration = time.perf_counter() - started
    _bucket[0] = _outside
    _restart()
    _tests.append({"key": _key(item), "duration": duration, "lines": sorted(lines)})


def pytest_sessionfinish(session, exitstatus):
    with open(_OUT, "w", encoding="utf-8") as handle:
        json.dump({"tests": _tests, "outside": sorted(_outside)}, handle)
'''

_STAMP_PLUGIN = r'''
import os
import time

import pytest

_STAMP = os.environ["HOTDOCS_SCORER_STAMP"]


def _key(item):
    return str(item.path) + "::" + item.nodeid.split("::", 1)[-1]


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    partial = _STAMP + ".part"
    with open(partial, "w", encoding="utf-8") as handle:
        handle.write(repr(time.time()) + "\t" + _key(item))
    os.replace(partial, _STAMP)
'''


@dataclass
class MutationResult:
    mutation_score: float | None
    mutation_error: str | None
    faulty_tests: list
    faulty_output: dict
    mutants: int
    killed: int
    survivors: list
    shared_sites_skipped: int
    signal_sites_skipped: int
    containment: str | None

    def to_dict(self) -> dict:
        return asdict(self)


class _Error(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass
class _Outcome:
    returncode: int
    reason: str | None  # None: exited; "limit": a time limit; "cap": the write cap
    elapsed: float
    output: str
    added: tuple | None


@dataclass
class _Site:
    kind: str
    adapter: object
    path: str | None
    site: object
    description: str
    location: tuple | None


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_module(name: str, path: Path):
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


def _load_run_environment(repo_root: Path):
    base = repo_root / "gen" / "run-environment"
    if not base.is_dir():
        base = _tool_root() / "gen" / "run-environment"
    return _load_module("run_environment", base / "run_environment.py")


def _load_adapter(kind: str, repo_root: Path):
    module = "kind_" + kind.replace("-", "_")
    path = repo_root / "gen" / f"kind-{kind}" / f"{module}.py"
    if not path.exists():
        path = _tool_root() / "gen" / f"kind-{kind}" / f"{module}.py"
    return _load_module(module, path)


def _read_text(path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _copy_entry(src: str, dst: str) -> None:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(src):
        os.symlink(os.readlink(src), dst)
    elif os.path.isdir(src):
        shutil.copytree(src, dst, symlinks=True)
    else:
        shutil.copy2(src, dst)


def _passed(outcome: _Outcome) -> bool:
    return outcome.reason is None and outcome.returncode == 0


def _baseline_message(outcome: _Outcome) -> str:
    if outcome.reason == "limit":
        message = f"mutation baseline timed out in the sandbox after {BASELINE_TIMEOUT} seconds"
    elif outcome.returncode < 0:
        message = f"mutation baseline killed in the sandbox by signal {-outcome.returncode}"
    else:
        message = f"mutation baseline failed in the sandbox: pytest exited {outcome.returncode}"
    if outcome.output:
        message += "\n" + "\n".join(outcome.output.splitlines()[-40:])
    return message


def _adapter_message(kind: str, exc: Exception) -> str:
    return f"{kind} adapter failed: {type(exc).__name__}: {exc}"


def _exempt_lines(path: Path, blocks: dict) -> set:
    lines = _read_text(path).splitlines()
    exempt = set()
    for i, text in enumerate(lines):
        match = _BEGIN.fullmatch(text.rstrip())
        if match is None or match.group(1) not in blocks:
            continue
        end_marker = f"# hotdocs-shared end {match.group(1)}"
        end = next((j for j in range(i + 1, len(lines)) if lines[j].rstrip() == end_marker), None)
        if end is not None and [l.rstrip() for l in lines[i + 1:end]] == blocks[match.group(1)]:
            exempt.update(range(i + 1, end + 2))
    return exempt


class _Job:
    """One sandbox copy of the repo, its snapshot and the scorer's own files."""

    def __init__(self, repo_root: Path, slug: str):
        self.repo_root = str(repo_root)
        self.slug = slug
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.code_dir = os.path.join(self.tmp, "gen", slug)
        self.files: dict = {}
        self.dirs: set = set()
        self.scorer_dir = None
        self.scorer_name = None
        self.base_entries = 0
        self.base_bytes = 0

    def build(self) -> None:
        listed = self._git_listing()
        if listed is None:
            listed = self._walk_listing()
        for rel in listed:
            src = os.path.join(self.repo_root, rel)
            if not os.path.lexists(src):
                continue
            _copy_entry(src, os.path.join(self.tmp, rel))
        if os.path.islink(self.code_dir):
            os.unlink(self.code_dir)
        elif os.path.isdir(self.code_dir):
            shutil.rmtree(self.code_dir)
        shutil.copytree(
            os.path.join(self.repo_root, "gen", self.slug),
            self.code_dir,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self._snapshot()
        self.base_entries, self.base_bytes, _ = self.count()
        self.scorer_dir = tempfile.mkdtemp(dir=self.tmp, prefix=".hotdocs-scorer-")
        self.scorer_name = os.path.basename(self.scorer_dir)
        Path(self.scorer_dir, "hotdocs_scorer_coverage.py").write_text(_COVERAGE_PLUGIN, encoding="utf-8")
        Path(self.scorer_dir, "hotdocs_scorer_stamp.py").write_text(_STAMP_PLUGIN, encoding="utf-8")

    def _git_listing(self):
        git = shutil.which("git") or "/usr/bin/git"
        try:
            proc = subprocess.run(
                [git, "ls-files", "-co", "--exclude-standard", "-z"],
                cwd=self.repo_root,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
            )
        except OSError:
            return None
        if proc.returncode != 0:
            return None
        return [os.fsdecode(p) for p in proc.stdout.split(b"\0") if p]

    def _walk_listing(self) -> list:
        rels = []
        total = 0
        for root, dirs, files in os.walk(self.repo_root):
            kept = [d for d in dirs if d not in _EXCLUDED_DIRS]
            links = [d for d in kept if os.path.islink(os.path.join(root, d))]
            dirs[:] = [d for d in kept if d not in links]
            for name in files + links:
                path = os.path.join(root, name)
                total += os.lstat(path).st_size
                rels.append(os.path.relpath(path, self.repo_root))
        if total > _COPY_LIMIT:
            raise _Error(f"sandbox copy over 500 MB outside git: {total // _MB} MB")
        return rels

    def _rel(self, root: str, name: str) -> str:
        return os.path.relpath(os.path.join(root, name), self.tmp)

    def _snapshot(self) -> None:
        for root, dirs, files in os.walk(self.tmp):
            names = list(files)
            keep = []
            for d in dirs:
                if d == "__pycache__":
                    continue
                if os.path.islink(os.path.join(root, d)):
                    names.append(d)
                else:
                    keep.append(d)
            dirs[:] = keep
            for d in keep:
                self.dirs.add(self._rel(root, d))
            for name in names:
                path = os.path.join(root, name)
                st = os.lstat(path)
                link = os.readlink(path) if os.path.islink(path) else None
                self.files[self._rel(root, name)] = [st.st_size, st.st_mtime_ns, link]

    def restore(self) -> None:
        seen = set()
        for root, dirs, files in os.walk(self.tmp):
            names = list(files)
            keep = []
            for d in dirs:
                path = os.path.join(root, d)
                rel = self._rel(root, d)
                if d == "__pycache__" or rel == self.scorer_name:
                    continue
                if os.path.islink(path):
                    names.append(d)
                elif rel in self.dirs:
                    keep.append(d)
                else:
                    shutil.rmtree(path, ignore_errors=True)
            dirs[:] = keep
            for name in names:
                rel = self._rel(root, name)
                entry = self.files.get(rel)
                if entry is None:
                    os.unlink(os.path.join(root, name))
                    continue
                seen.add(rel)
                st = os.lstat(os.path.join(root, name))
                if st.st_size != entry[0] or st.st_mtime_ns != entry[1]:
                    self._write_back(rel)
        for rel in self.dirs:
            os.makedirs(os.path.join(self.tmp, rel), exist_ok=True)
        for rel in self.files:
            if rel not in seen:
                self._write_back(rel)

    def _write_back(self, rel: str) -> None:
        target = os.path.join(self.tmp, rel)
        if os.path.isdir(target) and not os.path.islink(target):
            shutil.rmtree(target)
        elif os.path.lexists(target):
            os.unlink(target)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        entry = self.files[rel]
        if entry[2] is not None:
            os.symlink(entry[2], target)
        else:
            shutil.copy2(os.path.join(self.repo_root, rel), target)
        st = os.lstat(target)
        entry[0], entry[1] = st.st_size, st.st_mtime_ns

    def count(self, caps=None) -> tuple:
        entries = 0
        total = 0
        for root, dirs, files in os.walk(self.tmp):
            for name in dirs + files:
                try:
                    st = os.lstat(os.path.join(root, name))
                except OSError:
                    continue
                entries += 1
                total += st.st_size
            if caps is not None and (
                entries - self.base_entries > caps[0] or total - self.base_bytes > caps[1]
            ):
                return entries, total, True
        return entries, total, False


class _Scorer:
    def __init__(self, component_id: str, repo_root: Path, tests: list, environment):
        self.component_id = component_id
        self.slug = component_id.removeprefix("comp-")
        self.repo_root = repo_root
        self.tests = list(tests)
        self.environment = environment
        self.jobs: list = []
        self.faulty: list = []
        self.faulty_output: dict = {}
        self.note = None
        self.containment = None
        self.shared_skipped = 0
        self.signal_skipped = 0
        self.mutants = 0
        self.killed = 0
        self.survivors: list = []
        self.coverage = None
        self.test_limits: dict = {}
        self.mutant_limit = 2.0
        self.caps = None
        self.re = None

    def result(self, value, error) -> MutationResult:
        return MutationResult(
            mutation_score=value,
            mutation_error=error,
            faulty_tests=list(self.faulty),
            faulty_output=dict(self.faulty_output),
            mutants=self.mutants,
            killed=self.killed,
            survivors=list(self.survivors),
            shared_sites_skipped=self.shared_skipped,
            signal_sites_skipped=self.signal_skipped,
            containment=self.note,
        )

    def cleanup(self) -> None:
        for job in self.jobs:
            shutil.rmtree(job.tmp, ignore_errors=True)

    def _new_job(self) -> _Job:
        job = _Job(self.repo_root, self.slug)
        self.jobs.append(job)
        job.build()
        return job

    def run(self):
        self.re = _load_run_environment(self.repo_root)
        job = self._new_job()
        self._check_javascript(job)
        self.containment = self.re.containment()
        self.note = _get(self.containment, "note")
        if not self._baseline(job):
            return None
        self._coverage(job)
        sites = self._sites(job)
        results = self._run_mutants(sites)
        self.mutants = len(results)
        self.killed = results.count("killed")
        self.survivors = [s.description for s, r in zip(sites, results) if r != "killed"]
        return self.killed / self.mutants if self.mutants else 1.0

    # Language outside an asset

    def _check_javascript(self, job: _Job) -> None:
        files = []
        for root, dirs, names in os.walk(job.code_dir):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in names:
                if name.endswith(".py"):
                    rel = os.path.relpath(os.path.join(root, name), job.code_dir)
                    files.append(rel.replace(os.sep, "/"))
        for rel in sorted(files):
            tree = ast.parse(Path(job.code_dir, rel).read_bytes())
            docstrings = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    for first in node.body[:1]:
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
                    and _JS.search(node.value)
                    and (";" in node.value or "{" in node.value)
                ):
                    raise _Error(
                        f"javascript in a string at {rel}:{node.lineno}; "
                        "declare it as an asset (specs/architecture/asset-kinds.md)"
                    )

    # Runs

    def _prefix(self, writable=None) -> list:
        prefix = _get(self.containment, "prefix")
        if writable is None:
            return list(prefix())
        return list(prefix(writable=writable))

    def _run(self, job, args, timeout, prefix, scorer=False, extra_env=None, caps=None, measure=False):
        run_tmp = tempfile.mkdtemp(dir=job.tmp)
        token = secrets.token_hex(16)
        out_path = os.path.join(job.scorer_dir, f"output-{token}")
        stamp = os.path.join(job.scorer_dir, f"stamp-{token}")
        try:
            env = dict(os.environ)
            env.update(_get(self.environment, "env_for")(Path(job.code_dir)))
            path = [job.code_dir, job.scorer_dir] if scorer else [job.code_dir]
            env["PYTHONPATH"] = os.pathsep.join([*path, str(_get(self.environment, "plugin_dir"))])
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["HOTDOCS_CONTAINED"] = "1"
            env["TMPDIR"] = env["TMP"] = env["TEMP"] = run_tmp
            inherited = os.environ.get("HOTDOCS_RUNS")
            env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
            env["HOTDOCS_SCORER_STAMP"] = stamp
            env.update(extra_env or {})
            cmd = [
                *prefix,
                str(_get(self.environment, "interpreter")),
                "-m",
                "pytest",
                *_get(self.environment, "pytest_args")(),
                "--noconftest",
                "-p",
                "no:cacheprovider",
                *args,
            ]
            with open(out_path, "wb") as out:
                start = time.monotonic()
                proc = subprocess.Popen(
                    cmd,
                    cwd=job.code_dir,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                reason = None
                try:
                    reason = self._watch(proc, job, start + timeout, stamp, caps)
                finally:
                    if proc.poll() is None:
                        self.re.kill_tree(proc.pid)
                        proc.wait()
                    self.re.end_marked(token, proc.pid)
                elapsed = time.monotonic() - start
            with open(out_path, "rb") as handle:
                output = handle.read().decode("utf-8", "replace")
            added = None
            if measure:
                entries, total, _ = job.count()
                added = (max(0, entries - job.base_entries), max(0, total - job.base_bytes))
            return _Outcome(proc.returncode, reason, elapsed, output, added)
        finally:
            shutil.rmtree(run_tmp, ignore_errors=True)
            for leftover in (out_path, stamp, stamp + ".part"):
                with suppress(OSError):
                    os.unlink(leftover)
            job.restore()

    def _watch(self, proc, job, deadline, stamp, caps):
        if caps is None:
            try:
                proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                return "limit"
            return None
        next_count = time.monotonic() + 1.0
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "limit"
            try:
                proc.wait(timeout=min(0.1, remaining))
                return None
            except subprocess.TimeoutExpired:
                pass
            if self._test_over(stamp):
                return "limit"
            if time.monotonic() >= next_count:
                if job.count(caps)[2]:
                    return "cap"
                next_count = time.monotonic() + 1.0

    def _test_over(self, stamp: str) -> bool:
        try:
            with open(stamp, encoding="utf-8") as handle:
                started, key = handle.read().split("\t", 1)
        except FileNotFoundError:
            return False
        limit = self.test_limits.get(key)
        return limit is not None and time.time() - float(started) > limit

    def _signal_retry(self, job, args, measure=False) -> _Outcome:
        outcome = self._run(job, args, BASELINE_TIMEOUT, self._prefix(), measure=measure)
        if outcome.reason is None and outcome.returncode < 0:
            outcome = self._run(job, args, BASELINE_TIMEOUT, self._prefix(), measure=measure)
        return outcome

    # Baseline and faulty tests

    def _baseline_run(self, job, tests) -> _Outcome:
        outcome = self._signal_retry(job, [str(t) for t in tests], measure=True)
        if _passed(outcome):
            self.mutant_limit = max(2.0, 10 * outcome.elapsed)
            self.caps = (
                max(50_000, 10 * outcome.added[0]),
                max(2 * 1024 ** 3, 10 * outcome.added[1]),
            )
        return outcome

    def _baseline(self, job) -> bool:
        first = self._baseline_run(job, self.tests)
        if _passed(first):
            return True
        for test in self.tests:
            alone = self._signal_retry(job, [str(test)])
            if not _passed(alone):
                self.faulty.append(test)
                self.faulty_output[test] = "\n".join(alone.output.splitlines()[-20:])
        if not self.faulty:
            raise _Error(_baseline_message(first))
        self.tests = [t for t in self.tests if t not in self.faulty]
        if not self.tests:
            return False
        second = self._baseline_run(job, self.tests)
        if not _passed(second):
            raise _Error(_baseline_message(second))
        return True

    # Coverage

    def _coverage(self, job) -> None:
        out = os.path.join(job.scorer_dir, "coverage.json")
        outcome = self._run(
            job,
            ["-p", "hotdocs_scorer_coverage", *[str(t) for t in self.tests]],
            BASELINE_TIMEOUT,
            self._prefix(),
            scorer=True,
            extra_env={"HOTDOCS_SCORER_COVERAGE_OUT": out, "HOTDOCS_SCORER_ROOT": job.code_dir},
        )
        if not _passed(outcome) or not os.path.exists(out):
            return
        with open(out, encoding="utf-8") as handle:
            data = json.load(handle)
        if not data["tests"]:
            return
        self.coverage = {
            "order": [t["key"] for t in data["tests"]],
            "duration": {t["key"]: t["duration"] for t in data["tests"]},
            "lines": {t["key"]: {(rel, line) for rel, line in t["lines"]} for t in data["tests"]},
            "outside": {(rel, line) for rel, line in data["outside"]},
        }
        self.test_limits = {t["key"]: max(2.0, 10 * t["duration"]) for t in data["tests"]}

    # Sites

    def _shared_blocks(self) -> dict:
        library = _read_text(
            self.repo_root / "specs" / "components" / self.slug / "interface" / "library.md"
        )
        line = next((l for l in library.splitlines() if l.startswith("Implements:")), "")
        blocks = {}
        for doc in re.findall(r"`([^`]+)`", line):
            lines = _read_text(self.repo_root / doc).splitlines()
            for i, text in enumerate(lines):
                match = _SHARED_FENCE.fullmatch(text.strip())
                if match is None:
                    continue
                end = next(j for j in range(i + 1, len(lines)) if lines[j].strip() == "```")
                owner = "".join(lines[end + 1:end + 2]).strip()
                if owner != f"Tested by: {self.component_id}":
                    blocks[match.group(1)] = [l.rstrip() for l in lines[i + 1:end]]
        return blocks

    def _sites(self, job) -> list:
        blocks = self._shared_blocks()
        contained = _get(self.containment, "contained")
        python = _load_adapter("python", self.repo_root)
        try:
            found = list(python.strength_sites(Path(job.code_dir)))
        except Exception as exc:
            raise _Error(_adapter_message("python", exc))
        exempt_cache: dict = {}
        signal_cache: dict = {}
        sites = []
        for site in found:
            description = _get(site, "description")
            match = _SITE_LINE.match(description)
            rel, line = match.group(1), int(match.group(2))
            if rel not in exempt_cache:
                exempt_cache[rel] = _exempt_lines(Path(job.code_dir) / rel, blocks)
            if line in exempt_cache[rel]:
                self.shared_skipped += 1
                continue
            if not contained:
                if rel not in signal_cache:
                    signal_cache[rel] = self.re.signalling_lines(Path(job.code_dir) / rel)
                if line in signal_cache[rel]:
                    self.signal_skipped += 1
                    continue
            sites.append(_Site("python", python, None, site, description, (rel, line)))
        adapters = {"python": python}
        for asset in list(_get(self.environment, "assets"))[1:]:
            kind = _get(asset, "kind")
            path = _get(asset, "path")
            if kind not in adapters:
                adapters[kind] = _load_adapter(kind, self.repo_root)
            adapter = adapters[kind]
            try:
                found = list(adapter.strength_sites(Path(job.code_dir) / path))
            except Exception as exc:
                raise _Error(_adapter_message(kind, exc))
            for site in found:
                sites.append(_Site(kind, adapter, path, site, _get(site, "description"), None))
        return sites

    # Mutants

    def _jobs_wanted(self) -> int:
        if _get(self.containment, "tool") is None:
            return 1
        text = _read_text(self.repo_root / "specs" / "components" / self.slug / "component.md")
        lines = [l.strip() for l in text.splitlines()]
        front = lines[1:lines.index("---", 1)] if lines[:1] == ["---"] and "---" in lines[1:] else []
        if any(_MUTATION_JOBS_ONE.fullmatch(l) for l in front):
            return 1
        try:
            jobs = int(os.environ.get("HOTDOCS_MUTATION_JOBS", ""))
        except ValueError:
            jobs = 0
        return jobs if jobs > 0 else 2

    def _plan(self, site: _Site) -> list:
        tests = [str(t) for t in self.tests]
        if site.location is None or self.coverage is None:
            return [tests]
        cov = self.coverage
        if site.location in cov["outside"]:
            covering = list(cov["order"])
        else:
            covering = [k for k in cov["order"] if site.location in cov["lines"][k]]
        covering.sort(key=lambda k: cov["duration"][k])
        chosen = set(covering)
        rest = [k for k in cov["order"] if k not in chosen]
        return [run for run in (covering, rest) if run]

    def _mutant(self, job: _Job, site: _Site, rerun: bool) -> str:
        target = Path(job.code_dir) if site.path is None else Path(job.code_dir) / site.path
        try:
            site.adapter.apply_site(target, site.site)
        except Exception as exc:
            job.restore()
            raise _Error(_adapter_message(site.kind, exc))
        deadline = time.monotonic() + self.mutant_limit
        for keys in self._plan(site):
            outcome = self._run(
                job,
                ["-x", "-p", "hotdocs_scorer_stamp", *keys],
                deadline - time.monotonic(),
                self._prefix(Path(job.tmp)),
                scorer=True,
                caps=self.caps,
            )
            if outcome.reason == "cap":
                return "killed"
            if outcome.reason == "limit":
                if not rerun and os.getloadavg()[0] > os.cpu_count():
                    return "deferred"
                return "killed"
            if outcome.returncode != 0:
                return "killed"
        return "survived"

    def _run_mutants(self, sites: list) -> list:
        n = len(sites)
        if n == 0:
            return []
        jobs_n = min(self._jobs_wanted(), n)
        while len(self.jobs) < jobs_n:
            self._new_job()
        results: list = [None] * n
        lock = threading.Lock()
        stop = threading.Event()
        errors: list = []
        counter = [jobs_n]

        def worker(index, job):
            while index is not None and not stop.is_set():
                try:
                    results[index] = self._mutant(job, sites[index], False)
                except Exception as exc:
                    errors.append((index, exc))
                    stop.set()
                    return
                with lock:
                    index = counter[0] if counter[0] < n else None
                    counter[0] += 1

        threads = [threading.Thread(target=worker, args=(i, self.jobs[i])) for i in range(jobs_n)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if errors:
            raise min(errors, key=lambda e: e[0])[1]
        for i in range(n):
            if results[i] == "deferred":
                results[i] = self._mutant(self.jobs[0], sites[i], True)
        return results


def score(component_id: str, repo_root: Path, tests: list[str], environment) -> MutationResult:
    scorer = _Scorer(component_id, Path(repo_root), tests, environment)
    if not tests:
        return scorer.result(None, None)
    try:
        return scorer.result(scorer.run(), None)
    except _Error as exc:
        return scorer.result(None, exc.message)
    except Exception as exc:
        return scorer.result(None, f"mutation run failed: {type(exc).__name__}: {exc}")
    finally:
        scorer.cleanup()
