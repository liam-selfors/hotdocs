"""Adapter for the `python` asset kind (comp-kind-python)."""

import ast
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tomllib
from pathlib import Path

try:
    import fcntl
except ImportError:
    fcntl = None

KIND = "python"
GATE_VERSION = "kind-python@2.0.0"


class AssetError(Exception):
    """A failure of the code run by asset_runner's callable, or of its process."""


_SURFACE_PROGRAM = r"""import importlib,json,sys
print('\n'+json.dumps(sorted(n for n in dir(importlib.import_module(sys.argv[1])) if not n.startswith('_'))))"""

_DRIVER = r"""import importlib,json,sys
m,e,a=sys.argv[1:4]
try:
 f=getattr(importlib.import_module(m),e,None)
 o=json.dumps({'v':f(*json.loads(a))} if callable(f) else {'e':'no entry '+e})
except BaseException as x:
 o=json.dumps({'e':str(x)})
print('\n'+o)"""

_ENV_PROGRAM = r"""import ast,json,pathlib,platform,re,sys
from importlib.metadata import distributions,packages_distributions
n=lambda s:re.sub(r'[-_.]+','-',s.lower())
w=lambda l:n(re.split(r'[=<>!~\[;@ ]',l.strip(),maxsplit=1)[0])
D={}
for d in distributions():D.setdefault(n(str(d.metadata['Name'])),d)
R={'pytest'}|{k for k,d in D.items() if any(e.group=='pytest11' for e in d.entry_points)}
M=packages_distributions()
g=pathlib.Path(sys.argv[1])
for f in sorted(g.rglob('*.py')) if g.is_dir() else []:
 if '__pycache__' in f.parts:continue
 try:t=ast.parse(f.read_bytes())
 except (SyntaxError,ValueError):continue
 for x in ast.walk(t):
  ms=[a.name for a in x.names] if isinstance(x,ast.Import) else [x.module] if isinstance(x,ast.ImportFrom) and not x.level and x.module else []
  for m in ms:R|={n(k) for k in M.get(m.split('.')[0],[])}
if sys.argv[2]:R|={w(l) for l in pathlib.Path(sys.argv[2]).read_text(encoding='utf-8').splitlines() if l.strip() and l.strip()[0] not in '#-'}
if sys.argv[3:]:R|={n(x) for x in sys.argv[3].split(',') if x}
S={};Q=sorted(R)
while Q:
 k=Q.pop()
 if k in S or k not in D:continue
 S[k]=D[k].version
 for q in D[k].requires or []:
  if 'extra' not in q.partition(';')[2]:Q.append(n(re.match(r'[A-Za-z0-9._-]*',q.strip()).group()))
print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))"""

_NAME_SPLIT = re.compile(r"[=<>!~\[;@ ]")
_GIT_REF = re.compile(r"@\s*git\+\S+@[0-9a-f]{40}")


# ---------------------------------------------------------------- helpers


def _python_files(asset_file):
    files = []
    for p in asset_file.rglob("*.py"):
        rel = p.relative_to(asset_file)
        if "__pycache__" in rel.parts:
            continue
        files.append(("/".join(rel.parts), p))
    files.sort(key=lambda t: t[0])
    return files


def _module_name(asset_file):
    return asset_file.name.replace("-", "_")


def _interpreter():
    return os.environ.get("HOTDOCS_PYTHON") or sys.executable


def _run_child(interp, asset_file, args):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(asset_file)
    return subprocess.run(
        [interp, *args],
        env=env,
        cwd=str(asset_file),
        capture_output=True,
        text=True,
        timeout=30,
    )


def _last_json(stdout):
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except ValueError:
        return None


def _norm(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def _split_name(stripped):
    m = _NAME_SPLIT.search(stripped)
    head = stripped[: m.start()] if m else stripped
    return _norm(head), stripped[len(head):]


# ---------------------------------------------------------------- layout


def layout_errors(asset_file):
    errors = []
    for rel, path in _python_files(asset_file):
        try:
            ast.parse(path.read_bytes())
        except SyntaxError as e:
            errors.append(f"{rel}:{e.lineno or 0}: SyntaxError: {e.msg}")
        except ValueError as e:
            errors.append(f"{rel}:0: SyntaxError: {e}")
    return errors


# ---------------------------------------------------------------- surface


def surface(asset_file):
    try:
        proc = _run_child(
            _interpreter(), asset_file, ["-c", _SURFACE_PROGRAM, _module_name(asset_file)]
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"names": []}
    if proc.returncode != 0:
        return {"names": []}
    value = _last_json(proc.stdout)
    if not isinstance(value, list):
        return {"names": []}
    return {"names": value}


# ---------------------------------------------------------------- provision


def _fail(reason, sha):
    return {
        "ok": False,
        "reason": "python environment: " + reason,
        "versions": {},
        "lockfile_sha256": sha,
        "interpreter": None,
    }


def _upstreams(repo_root):
    try:
        with open(repo_root / "hotdocs.toml", "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return []
    ups = data.get("upstream")
    if not isinstance(ups, list):
        return []
    return [
        u["distribution"]
        for u in ups
        if isinstance(u, dict) and isinstance(u.get("distribution"), str)
    ]


def _versions(interp, repo_root, lock_arg, upstreams):
    try:
        proc = subprocess.run(
            [interp, "-I", "-c", _ENV_PROGRAM, str(repo_root / "gen"), lock_arg, ",".join(upstreams)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    value = _last_json(proc.stdout)
    if not isinstance(value, dict):
        return None
    return value


def _command(cmd, program):
    """Run a provisioning command; return an error reason or None."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return f"{program} timed out"
    if proc.returncode != 0:
        lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
        return lines[-1] if lines else f"{program} exited {proc.returncode}"
    return None


def _pinned_exactly(req_lines, name, upstream):
    for line in req_lines:
        line_name, rest = _split_name(line)
        if line_name != name:
            continue
        if rest.startswith("["):
            close = rest.find("]")
            if close >= 0:
                rest = rest[close + 1:]
        if rest.startswith("==") and not rest.startswith("==="):
            return True
        if upstream and _GIT_REF.fullmatch(rest.strip()):
            return True
    return False


def provision(repo_root):
    env_spec = repo_root / "environments" / "python"
    pin_file = env_spec / "python-version"
    lock = env_spec / "requirements.lock"

    has_lock = lock.is_file()
    sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if has_lock else None

    pin = pin_file.read_text(encoding="utf-8").strip() if pin_file.is_file() else ""
    running = platform.python_version()
    if pin and not (running == pin or running.startswith(pin + ".")):
        return _fail(f"needs Python {pin}, found {running}", sha)

    upstreams = _upstreams(repo_root)

    if not has_lock:
        versions = _versions(sys.executable, repo_root, "", upstreams)
        if versions is None:
            return _fail("python version check failed", sha)
        if pin:
            versions["python"] = pin
        return {
            "ok": True,
            "reason": "",
            "versions": versions,
            "lockfile_sha256": None,
            "interpreter": sys.executable,
        }

    # 1. Pin check.
    req_lines = [
        line.strip()
        for line in lock.read_text(encoding="utf-8").splitlines()
        if line.strip() and line.strip()[0] not in "#-"
    ]
    if not any(_split_name(line)[0] == "pytest" for line in req_lines):
        return _fail("requirements.lock does not pin pytest", sha)

    # 2. Serialize.
    root = repo_root.absolute()
    env_root = root / ".hotdocs" / "env"
    try:
        env_root.mkdir(parents=True, exist_ok=True)
        handle = open(env_root / "python.lock", "a")
    except OSError as e:
        return _fail(str(e), sha)
    try:
        if fcntl is not None:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX)
            except OSError as e:
                return _fail(str(e), sha)
        return _provision_locked(repo_root, env_root, lock, sha, pin, upstreams, req_lines)
    finally:
        handle.close()


def _provision_locked(repo_root, env_root, lock, sha, pin, upstreams, req_lines):
    # 3. Environment.
    env = env_root / "python"
    if os.name == "nt":
        interp = str(env / "Scripts" / "python.exe")
    else:
        interp = str(env / "bin" / "python")
    marker = f"{sha} {platform.python_version()}"
    marker_file = env / ".lock-sha256"
    current = marker_file.read_bytes() if marker_file.is_file() else None
    usable = os.path.isfile(interp) and os.access(interp, os.X_OK)
    if not usable or current != marker.encode("utf-8"):
        err = _command([sys.executable, "-m", "venv", "--clear", str(env)], "venv")
        if err is not None:
            return _fail(err, sha)
        err = _command(
            [interp, "-m", "pip", "install", "--no-input",
             "--disable-pip-version-check", "-r", str(lock)],
            "pip",
        )
        if err is not None:
            return _fail(err, sha)
        marker_file.write_bytes(marker.encode("utf-8"))

    # 4. Versions.
    versions = _versions(interp, repo_root, str(lock), upstreams)
    if versions is None:
        return _fail("python version check failed", sha)
    if pin:
        versions["python"] = pin

    # 5. Exact pins.
    upstream_names = {_norm(u) for u in upstreams}
    unpinned = sorted(
        name
        for name in versions.get("packages", {})
        if not _pinned_exactly(req_lines, name, name in upstream_names)
    )
    if unpinned:
        return _fail("requirements.lock does not pin exactly: " + ", ".join(unpinned), sha)

    return {
        "ok": True,
        "reason": "",
        "versions": versions,
        "lockfile_sha256": sha,
        "interpreter": interp,
    }


# ---------------------------------------------------------------- runner


def asset_runner(asset_file):
    module = _module_name(asset_file)

    def run(entry, args):
        interp = _interpreter()
        try:
            proc = _run_child(interp, asset_file, ["-c", _DRIVER, module, entry, json.dumps(args)])
        except subprocess.TimeoutExpired:
            raise AssetError("timed out after 30 seconds")
        except OSError:
            raise AssetError(f"cannot start {interp}")
        value = _last_json(proc.stdout)
        if isinstance(value, dict):
            if "v" in value:
                return value["v"]
            raise AssetError(value["e"])
        lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        raise AssetError(f"python exited {proc.returncode}: {last}")

    return run


# ---------------------------------------------------------------- strength

_CMP_SWAP = {
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.Lt: ast.GtE, ast.GtE: ast.Lt,
    ast.Gt: ast.LtE, ast.LtE: ast.Gt,
    ast.Is: ast.IsNot, ast.IsNot: ast.Is,
    ast.In: ast.NotIn, ast.NotIn: ast.In,
}
_BOOL_SWAP = {ast.And: ast.Or, ast.Or: ast.And}
_BIN_SWAP = {
    ast.Add: ast.Sub, ast.Sub: ast.Add,
    ast.Mult: ast.Div, ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mod, ast.Mod: ast.FloorDiv,
}


def _site_nodes(tree):
    flush_values = {
        id(kw.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for kw in node.keywords
        if kw.arg == "flush"
    }
    nodes = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            if len(node.ops) == 1:
                nodes.append(node)
        elif isinstance(node, ast.BoolOp):
            nodes.append(node)
        elif isinstance(node, ast.BinOp):
            if type(node.op) in _BIN_SWAP:
                nodes.append(node)
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, bool) and id(node) not in flush_values:
                nodes.append(node)
    return nodes


def _toggle(node):
    if isinstance(node, ast.Compare):
        node.ops[0] = _CMP_SWAP[type(node.ops[0])]()
    elif isinstance(node, ast.BoolOp):
        node.op = _BOOL_SWAP[type(node.op)]()
    elif isinstance(node, ast.BinOp):
        node.op = _BIN_SWAP[type(node.op)]()
    else:
        node.value = not node.value


def _describe(rel, node):
    before = ast.unparse(node)
    _toggle(node)
    after = ast.unparse(node)
    _toggle(node)
    return f"{rel}:{node.lineno}: {before} -> {after}"


def strength_sites(asset_file):
    sites = []
    for rel, path in _python_files(asset_file):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for index, node in enumerate(_site_nodes(tree)):
            sites.append({"description": _describe(rel, node), "file": rel, "index": index})
    return sites


def apply_site(asset_file, site):
    rel = site["file"]
    path = asset_file / rel
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = _site_nodes(tree)
    index = site["index"]
    if index not in range(len(nodes)) or _describe(rel, nodes[index]) != site["description"]:
        raise ValueError(f"no site {index} matching {site['description']!r} in {rel}")
    _toggle(nodes[index])
    path.write_text(ast.unparse(tree), encoding="utf-8")


# ---------------------------------------------------------------- guidance


def guidance():
    return {"generator": "", "test_author": ""}
