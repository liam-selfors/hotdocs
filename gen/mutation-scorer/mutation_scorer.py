"""Mutation scorer: measures how strong a component's passing tests are.

Copies the component's code into a sandbox, applies one small wrong change
at a time (Python sites, then each declared asset's sites), and reports the
share of those mutants the tests catch (specs/architecture/mutation-runs.md).
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

BASELINE_TIMEOUT = 300
_JS_PATTERN = re.compile(r"\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s")
_SHARED_FENCE = re.compile(r"```python shared=([a-z][a-z0-9]*(?:-[a-z0-9]+)*)")
_SITE_LINE = re.compile(r"(.*?):(\d+):")
_RUNS_VAR = re.compile(r"(?:^|\s)HOTDOCS_RUNS=(\S*)")


@dataclass
class MutationResult:
    mutation_score: float | None = None
    mutation_error: str | None = None
    faulty_tests: list = field(default_factory=list)
    mutants: int = 0
    killed: int = 0
    survivors: list = field(default_factory=list)
    shared_sites_skipped: int = 0

    def to_dict(self) -> dict:
        return {
            "mutation_score": self.mutation_score,
            "mutation_error": self.mutation_error,
            "faulty_tests": list(self.faulty_tests),
            "mutants": self.mutants,
            "killed": self.killed,
            "survivors": list(self.survivors),
            "shared_sites_skipped": self.shared_sites_skipped,
        }


class _AdapterFailure(Exception):
    """An exception raised by an asset kind's adapter call."""


def _get(obj, name):
    return obj[name] if isinstance(obj, dict) else getattr(obj, name)


def _call_adapter(kind, fn, *args):
    try:
        return fn(*args)
    except Exception as exc:
        raise _AdapterFailure(
            f"{kind} adapter failed: {type(exc).__name__}: {exc}"
        ) from exc


def _tool_root() -> Path:
    return next(p for p in Path(__file__).resolve().parents if p.name == "gen").parent


def _load_adapter(kind: str, repo_root: Path):
    module = kind.replace("-", "_")
    rel = Path("gen") / f"kind-{kind}" / f"kind_{module}.py"
    path = repo_root / rel
    if not path.is_file():
        path = _tool_root() / rel
    name = f"kind_{module}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = previous
    return mod


def _py_files(root: Path) -> list:
    return sorted(
        (p for p in root.rglob("*.py") if "__pycache__" not in p.relative_to(root).parts),
        key=lambda p: p.relative_to(root).as_posix(),
    )


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


# --- Language outside an asset -------------------------------------------


def _docstring_ids(tree) -> set:
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            for first in node.body[:1]:
                if (
                    isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)
                ):
                    ids.add(id(first.value))
    return ids


def _javascript_error(copy: Path):
    for path in _py_files(copy):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        docstrings = _docstring_ids(tree)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in docstrings
                and len(node.value) >= 200
                and _JS_PATTERN.search(node.value)
                and (";" in node.value or "{" in node.value)
            ):
                rel = path.relative_to(copy).as_posix()
                return (
                    f"javascript in a string at {rel}:{node.lineno}; "
                    "declare it as an asset (specs/architecture/asset-kinds.md)"
                )
    return None


# --- Shared blocks ---------------------------------------------------------


def _shared_blocks(text: str, component_id: str) -> dict:
    lines = text.splitlines()
    blocks = {}
    for idx, line in enumerate(lines):
        m = _SHARED_FENCE.fullmatch(line.strip())
        if m:
            close = next(j for j in range(idx + 1, len(lines)) if lines[j].strip() == "```")
            owner = "".join(lines[close + 1:close + 2]).strip().removeprefix("Tested by: ")
            if owner != component_id:
                blocks[m.group(1)] = [l.rstrip() for l in lines[idx + 1:close]]
    return blocks


def _shared_ranges(component_id: str, repo_root: Path, slug: str, copy: Path) -> list:
    library = _read_text(repo_root / "specs" / "components" / slug / "interface" / "library.md")
    docs = [
        doc
        for line in library.splitlines()
        if line.startswith("Implements:")
        for doc in re.findall(r"`([^`]+)`", line)
    ]
    blocks = {}
    for doc in docs:
        blocks.update(_shared_blocks(_read_text(repo_root / doc), component_id))
    ranges = []
    for path in _py_files(copy):
        rel = path.relative_to(copy).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for name, block in blocks.items():
            begin = f"# hotdocs-shared begin {name}"
            end = f"# hotdocs-shared end {name}"
            n = len(block)
            for idx, line in enumerate(lines):
                if line.rstrip() == begin and [l.rstrip() for l in lines[idx + 1:idx + 2 + n]] == block + [end]:
                    ranges.append((rel, idx + 1, idx + n + 2))
    return ranges


def _in_ranges(description: str, ranges: list) -> bool:
    m = _SITE_LINE.match(description)
    line = int(m.group(2))
    return any(rel == m.group(1) and start <= line <= end for rel, start, end in ranges)


# --- Runs --------------------------------------------------------------------


def _kill(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def _descendants(pid: int) -> list:
    out = subprocess.run(
        ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True
    ).stdout
    children = {}
    for line in out.splitlines():
        child, parent = line.split()
        children.setdefault(int(parent), []).append(int(child))
    found = []
    queue = [pid]
    while queue:
        for child in children.get(queue.pop(), []):
            found.append(child)
            queue.append(child)
    return found


def _kill_tree(proc) -> None:
    for pid in _descendants(proc.pid):
        _kill(pid)
    proc.kill()
    proc.wait()


def _marked_pids(token: str):
    if sys.platform == "darwin":
        out = subprocess.run(
            ["ps", "-E", "-o", "pid=,command=", "-U", str(os.getuid())],
            capture_output=True,
            text=True,
        ).stdout
        for line in out.splitlines():
            pid_text, _, rest = line.strip().partition(" ")
            if any(token in m.group(1).split(":") for m in _RUNS_VAR.finditer(rest)):
                yield int(pid_text)
    else:
        for entry in Path("/proc").iterdir():
            try:
                if not entry.name.isdigit() or entry.stat().st_uid != os.getuid():
                    continue
                environ = (entry / "environ").read_bytes()
            except OSError:
                continue
            for var in environ.split(b"\0"):
                if var.startswith(b"HOTDOCS_RUNS=") and token in var[13:].decode(errors="replace").split(":"):
                    yield int(entry.name)


def _end_marked(token: str, run_pid: int) -> None:
    for pid in list(_marked_pids(token)):
        if pid not in (run_pid, os.getpid()):
            _kill(pid)


def _run(cmd: list, cwd: Path, env: dict, timeout: float):
    token = secrets.token_hex(16)
    run_env = dict(env)
    inherited = run_env.get("HOTDOCS_RUNS", "")
    run_env["HOTDOCS_RUNS"] = f"{inherited}:{token}" if inherited else token
    start = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=run_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        code = None
    elapsed = time.monotonic() - start
    _end_marked(token, proc.pid)
    return code, elapsed


def _baseline_message(code) -> str:
    if code is None:
        return f"mutation baseline timed out in the sandbox after {BASELINE_TIMEOUT} seconds"
    return f"mutation baseline failed in the sandbox: pytest exited {code}"


# --- Scoring -----------------------------------------------------------------


def _build_sandbox(repo_root: Path, slug: str, tmp: Path) -> Path:
    gen_src = repo_root / "gen"
    copy = tmp / "gen" / slug
    shutil.copytree(gen_src / slug, copy, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
    for other in sorted(gen_src.iterdir()):
        if other.is_dir() and other.name != slug:
            (tmp / "gen" / other.name).symlink_to(other)
    return copy


def _score(component_id, repo_root: Path, tests: list, environment, tmp: Path, result: MutationResult) -> None:
    slug = component_id.removeprefix("comp-")
    copy = _build_sandbox(repo_root, slug, tmp)

    js_error = _javascript_error(copy)
    if js_error:
        result.mutation_error = js_error
        return

    base_cmd = [
        str(_get(environment, "interpreter")),
        "-m",
        "pytest",
        *_get(environment, "pytest_args")(),
        "--noconftest",
        "-p",
        "no:cacheprovider",
    ]
    env = dict(os.environ)
    env.update({str(k): str(v) for k, v in dict(_get(environment, "env_for")(copy)).items()})
    env["PYTHONPATH"] = f"{copy}{os.pathsep}{_get(environment, 'plugin_dir')}"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def run(files, timeout):
        return _run([*base_cmd, *files], copy, env, timeout)

    code, elapsed = run(tests, BASELINE_TIMEOUT)
    if code != 0:
        for test in tests:
            alone, _ = run([test], BASELINE_TIMEOUT)
            if alone != 0:
                result.faulty_tests.append(test)
        remaining = [t for t in tests if t not in result.faulty_tests]
        if not remaining:
            return
        if result.faulty_tests:
            code, elapsed = run(remaining, BASELINE_TIMEOUT)
        if code != 0:
            result.mutation_error = _baseline_message(code)
            return
        tests = remaining

    python = _load_adapter("python", repo_root)
    py_sites = list(_call_adapter("python", python.strength_sites, copy))
    ranges = _shared_ranges(component_id, repo_root, slug, copy)
    kept = [s for s in py_sites if not _in_ranges(_get(s, "description"), ranges)]
    result.shared_sites_skipped = len(py_sites) - len(kept)

    mutants = [("python", python, copy, site) for site in kept]
    for asset in list(_get(environment, "assets"))[1:]:
        kind = _get(asset, "kind")
        target = copy / _get(asset, "path")
        adapter = _load_adapter(kind, repo_root)
        mutants += [(kind, adapter, target, site) for site in _call_adapter(kind, adapter.strength_sites, target)]

    originals = {p: p.read_bytes() for p in copy.rglob("*") if p.is_file()}
    timeout = max(2.0, 10 * elapsed)
    for kind, adapter, target, site in mutants:
        _call_adapter(kind, adapter.apply_site, target, site)
        code, _ = run(tests, timeout)
        for path, data in originals.items():
            path.write_bytes(data)
        result.mutants += 1
        if code != 0:
            result.killed += 1
        else:
            result.survivors.append(_get(site, "description"))

    result.mutation_score = result.killed / result.mutants if result.mutants else 1.0


def score(component_id: str, repo_root: Path, tests: list, environment) -> MutationResult:
    result = MutationResult()
    if not tests:
        return result
    try:
        with tempfile.TemporaryDirectory(prefix="hotdocs-mutation-", ignore_cleanup_errors=True) as tmp:
            _score(component_id, Path(repo_root).resolve(), list(tests), environment, Path(tmp).resolve(), result)
    except _AdapterFailure as exc:
        result.mutation_score = None
        result.mutation_error = str(exc)
    except Exception as exc:
        result.mutation_score = None
        result.mutation_error = f"mutation run failed: {type(exc).__name__}: {exc}"
    return result
