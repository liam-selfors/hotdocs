"""Adapter for the ``container-policy`` asset kind."""

import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

KIND = "container-policy"
GATE_VERSION = "kind-container-policy@1.0.0"
CONTAINER_ENGINES = ("podman", "docker")
PROBE_IMAGE = "docker.io/library/python:3.13-slim"
TIMEOUT_SECONDS = 30


class AssetError(Exception):
    """The one exception type the asset_runner callable raises."""


_NEEDS = "container-policy needs podman >= 4.0 or docker >= 24.0"

_PATTERNS = (
    ("--network", r"--network=none"),
    ("--read-only", r"--read-only"),
    ("--cap-drop", r"--cap-drop=all"),
    ("--security-opt", r"--security-opt=no-new-privileges"),
    ("--memory", r"--memory=[0-9]+[kmg]"),
    ("--memory-swap", r"--memory-swap=[0-9]+[kmg]"),
    ("--pids-limit", r"--pids-limit=0*[1-9][0-9]*"),
    ("--cpus", r"--cpus=[0-9]+(\.[0-9]+)?"),
    ("--ulimit=nofile", r"--ulimit=nofile=[0-9]+:[0-9]+"),
)

_MINIMUMS = {"podman": (4, 0), "docker": (24, 0)}

_PROBE = '''import json
import os
import resource


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def writable(path):
    try:
        with open(path, "w"):
            pass
    except OSError:
        return False
    return True


def network():
    try:
        names = os.listdir("/sys/class/net")
    except OSError:
        return None
    return any(n != "lo" for n in names)


def root_mount():
    text = read("/proc/mounts")
    if text is None:
        return None
    found = None
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[1] == "/":
            found = fields[3].split(",")[0]
    return found


def status(key):
    text = read("/proc/self/status")
    if text is None:
        return None
    for line in text.splitlines():
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def limit(path):
    text = read(path)
    if text is None:
        return None
    text = text.strip()
    if text == "max":
        return text
    return int(text)


def stripped(path):
    text = read(path)
    if text is None:
        return None
    return text.strip()


nnp = status("NoNewPrivs")
result = dict(
    network=network(),
    root_mount=root_mount(),
    bundle_writable=writable("/sandbox/bundle/x"),
    work_writable=writable("/sandbox/work/x"),
    cap_bnd=status("CapBnd"),
    no_new_privs=None if nnp is None else int(nnp),
    memory_max=limit("/sys/fs/cgroup/memory.max"),
    swap_max=limit("/sys/fs/cgroup/memory.swap.max"),
    pids_max=limit("/sys/fs/cgroup/pids.max"),
    cpu_max=stripped("/sys/fs/cgroup/cpu.max"),
    nofile=list(resource.getrlimit(resource.RLIMIT_NOFILE)),
    uid=os.getuid(),
)
print(json.dumps(result))
'''

_GENERATOR_GUIDANCE = (
    "Write one option per line, exactly as the interface lists them, in\n"
    "Layout's spelling, with no comments and no option the interface does\n"
    "not list."
)

_TEST_AUTHOR_GUIDANCE = (
    "Call the policy only through the `asset_runner` fixture:\n"
    "`probe = asset_runner(\"<declared path>\")(\"probe\", [])`, then compare\n"
    "`probe` with one exact expected dict, every key Running criteria lists,\n"
    "written out in the test, `uid` as `os.getuid()`: each option the interface names moves exactly\n"
    "one key (`--memory=512m` makes `memory_max` 536870912, `--cpus=1` makes\n"
    "`cpu_max` `\"100000 100000\"`). Never read the policy file's lines and\n"
    "never start `podman` or `docker` yourself. A run takes about a second:\n"
    "call the probe once per test."
)


def _parse(asset_file):
    """Return (errors, options) where options is a list of (line, option, name)."""
    try:
        text = Path(asset_file).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return ["parse error: not UTF-8"], []
    errors = []
    options = []
    seen = set()
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name = None
        for option_name, pattern in _PATTERNS:
            if re.fullmatch(pattern, line):
                name = option_name
                break
        if name is None:
            errors.append(f"line {n}: option not allowed: {line}")
        elif name in seen:
            errors.append(f"line {n}: duplicate {name}")
        else:
            seen.add(name)
            options.append((n, line, name))
    return errors, options


def layout_errors(asset_file):
    return _parse(asset_file)[0]


def surface(asset_file):
    errors, options = _parse(asset_file)
    if errors:
        return {"names": []}
    return {"names": sorted(name for _, _, name in options)}


def _call(args, timeout):
    """Run one engine command; None when it timed out."""
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def _last_line(proc, kind):
    for stream in (proc.stderr, proc.stdout):
        lines = [line.strip() for line in (stream or "").splitlines() if line.strip()]
        if lines:
            return lines[-1]
    return f"{kind} exited {proc.returncode}"


def _find_engine():
    """Return (found path, kind, version) of the first usable engine, else None."""
    for name in CONTAINER_ENGINES:
        path = shutil.which(name)
        if path is None:
            continue
        proc = _call([path, "--version"], 30)
        if proc is None or proc.returncode != 0:
            continue
        out = proc.stdout or ""
        kind = (out.split() or [""])[0].lower()
        minimum = _MINIMUMS.get(kind)
        match = re.search(r"[0-9]+(\.[0-9]+)+", out)
        if minimum is None or match is None:
            continue
        parts = match.group(0).split(".")
        if (int(parts[0]), int(parts[1])) >= minimum:
            return path, kind, match.group(0)
    return None


def _result(ok, reason, versions):
    return {
        "ok": ok,
        "reason": reason,
        "versions": versions,
        "lockfile_sha256": None,
        "interpreter": None,
    }


def provision(repo_root):
    engine = _find_engine()
    if engine is None:
        return _result(False, _NEEDS, {})
    path, kind, version = engine
    versions = {kind: version}
    info = _call([path, "info"], 30)
    if info is None or info.returncode != 0:
        return _result(
            False, f"container-policy environment: {kind} is not running", versions
        )
    inspect = _call([path, "image", "inspect", PROBE_IMAGE], 30)
    if inspect is None or inspect.returncode != 0:
        pull = _call([path, "pull", PROBE_IMAGE], 600)
        if pull is None:
            return _result(
                False,
                "container-policy environment: pull failed: timed out after 600 seconds",
                versions,
            )
        if pull.returncode != 0:
            return _result(
                False,
                f"container-policy environment: pull failed: {_last_line(pull, kind)}",
                versions,
            )
    return _result(True, "", versions)


def asset_runner(asset_file):
    def run(entry, args):
        if entry != "probe":
            raise AssetError(f"no entry {entry}")
        errors, options = _parse(asset_file)
        if errors:
            raise AssetError(f"invalid layout: {errors[0]}")
        engine = _find_engine()
        if engine is None:
            raise AssetError(_NEEDS)
        path, kind, _version = engine
        root = tempfile.mkdtemp()
        try:
            for d in ("bundle", "work", "tmp"):
                os.mkdir(f"{root}/{d}")
            Path(f"{root}/work/probe.py").write_text(_PROBE, encoding="utf-8")
            name = "hotdocs-" + secrets.token_hex(6)
            if kind == "podman":
                user = "--userns=keep-id"
            else:
                user = f"--user={os.getuid()}:{os.getgid()}"
            command = [path, "run", "--rm", "--name", name, "--pull=never"]
            command += [option for _, option, _ in options]
            command += [
                user,
                f"--volume={root}/bundle:/sandbox/bundle:ro",
                f"--volume={root}/work:/sandbox/work",
                f"--volume={root}/tmp:/sandbox/tmp",
                "--workdir=/sandbox",
                "--env=HOME=/sandbox/tmp",
                "--env=TMPDIR=/sandbox/tmp",
                PROBE_IMAGE,
                "python",
                "/sandbox/work/probe.py",
            ]
            timeout = TIMEOUT_SECONDS
            proc = _call(command, timeout)
            if proc is None:
                _call([path, "rm", "--force", name], 30)
                raise AssetError(f"timed out after {timeout} seconds")
            if proc.returncode != 0:
                raise AssetError(_last_line(proc, kind))
            lines = [line for line in (proc.stdout or "").splitlines() if line.strip()]
            try:
                value = json.loads(lines[-1])
            except (IndexError, ValueError):
                raise AssetError("probe printed no JSON")
            if not isinstance(value, dict):
                raise AssetError("probe printed no JSON")
            return value
        finally:
            shutil.rmtree(root, ignore_errors=True)

    return run


def strength_sites(asset_file):
    errors, options = _parse(asset_file)
    if errors:
        return []
    return [
        {"description": f"{n}: {option} removed", "line": n, "option": option}
        for n, option, _ in options
    ]


def apply_site(asset_file, site):
    path = Path(asset_file)
    pieces = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    index = site["line"] - 1
    if not 0 <= index < len(pieces) or pieces[index].strip() != site["option"]:
        raise ValueError(f"no option {site['option']} at line {site['line']}")
    del pieces[index]
    path.write_bytes("".join(pieces).encode("utf-8"))


def guidance():
    return {"generator": _GENERATOR_GUIDANCE, "test_author": _TEST_AUTHOR_GUIDANCE}
