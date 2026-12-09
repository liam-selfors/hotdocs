"""Adapter for the `python` asset kind (comp-kind-python)."""

import ast
import hashlib
import json
import os
import platform
import re
import subprocess
import sys

try:
    import fcntl
except ImportError:
    fcntl = None

KIND = "python"
GATE_VERSION = "kind-python@2.0.0"


class AssetError(Exception):
    """A failure of the code under test or of its process."""


_SURFACE_PROGRAM = "\n".join([
    r"import importlib,json,sys",
    r"print('\n'+json.dumps(sorted(n for n in dir(importlib.import_module(sys.argv[1])) if not n.startswith('_'))))",
])

_DRIVER = "\n".join([
    r"import importlib,json,sys",
    r"m,e,a=sys.argv[1:4]",
    r"try:",
    r" f=getattr(importlib.import_module(m),e,None)",
    r" o=json.dumps({'v':f(*json.loads(a))} if callable(f) else {'e':'no entry '+e})",
    r"except BaseException as x:",
    r" o=json.dumps({'e':str(x)})",
    r"print('\n'+o)",
])

_ENV_PROGRAM = "\n".join([
    r"import ast,json,pathlib,platform,re,sys",
    r"from importlib.metadata import distributions,packages_distributions",
    r"n=lambda s:re.sub(r'[-_.]+','-',s.lower())",
    r"w=lambda l:n(re.split(r'[=<>!~\[;@ ]',l.strip(),maxsplit=1)[0])",
    r"D={}",
    r"for d in distributions():D.setdefault(n(str(d.metadata['Name'])),d)",
    r"R={'pytest'}|{k for k,d in D.items() if any(e.group=='pytest11' for e in d.entry_points)}",
    r"M=packages_distributions()",
    r"g=pathlib.Path(sys.argv[1])",
    r"for f in sorted(g.rglob('*.py')) if g.is_dir() else []:",
    r" if '__pycache__' in f.parts:continue",
    r" try:t=ast.parse(f.read_bytes())",
    r" except (SyntaxError,ValueError):continue",
    r" for x in ast.walk(t):",
    r"  ms=[a.name for a in x.names] if isinstance(x,ast.Import) else [x.module] if isinstance(x,ast.ImportFrom) and not x.level and x.module else []",
    r"  for m in ms:R|={n(k) for k in M.get(m.split('.')[0],[])}",
    r"if sys.argv[2]:R|={w(l) for l in pathlib.Path(sys.argv[2]).read_text(encoding='utf-8').splitlines() if l.strip() and l.strip()[0] not in '#-'}",
    r"S={};Q=sorted(R)",
    r"while Q:",
    r" k=Q.pop()",
    r" if k in S or k not in D:continue",
    r" S[k]=D[k].version",
    r" for q in D[k].requires or []:",
    r"  if 'extra' not in q.partition(';')[2]:Q.append(n(re.match(r'[A-Za-z0-9._-]*',q.strip()).group()))",
    r"print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))",
])

_NAME_END = r"[=<>!~\[;@ ]"


# --- the code directory -----------------------------------------------------

def _python_files(asset_file):
    rels = []
    for p in asset_file.rglob("*.py"):
        rel = p.relative_to(asset_file)
        if "__pycache__" in rel.parts or not p.is_file():
            continue
        rels.append(rel.as_posix())
    return sorted(rels)


def _module_name(asset_file):
    return asset_file.name.replace("-", "_")


def _interpreter():
    return os.environ.get("HOTDOCS_PYTHON") or sys.executable


def _run_in(asset_file, interpreter, args):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(asset_file)
    return subprocess.run(
        [interpreter, *args],
        cwd=asset_file,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def _last_json(text):
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except ValueError:
        return None


def _last_stderr_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


# --- layout -----------------------------------------------------------------

def layout_errors(asset_file):
    errors = []
    for rel in _python_files(asset_file):
        try:
            ast.parse((asset_file / rel).read_bytes())
        except (SyntaxError, ValueError) as exc:
            line = getattr(exc, "lineno", None) or 0
            msg = exc.msg if isinstance(exc, SyntaxError) else str(exc)
            errors.append(f"{rel}:{line}: SyntaxError: {msg}")
    return errors


# --- surface ----------------------------------------------------------------

def surface(asset_file):
    try:
        proc = _run_in(asset_file, _interpreter(),
                       ["-c", _SURFACE_PROGRAM, _module_name(asset_file)])
    except (OSError, subprocess.TimeoutExpired):
        return {"names": []}
    if proc.returncode != 0:
        return {"names": []}
    value = _last_json(proc.stdout)
    return {"names": value if isinstance(value, list) else []}


# --- provision --------------------------------------------------------------

def _norm(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def _req_name(line):
    return _norm(re.split(_NAME_END, line, maxsplit=1)[0])


def _result(ok, reason, versions, sha, interpreter):
    return {
        "ok": ok,
        "reason": reason,
        "versions": versions,
        "lockfile_sha256": sha,
        "interpreter": interpreter,
    }


def _fail(reason, sha):
    return _result(False, "python environment: " + reason, {}, sha, None)


def _versions(interpreter, repo_root, lock_arg):
    try:
        proc = subprocess.run(
            [interpreter, "-I", "-c", _ENV_PROGRAM, str(repo_root / "gen"), lock_arg],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None
    if proc.returncode != 0:
        return None
    value = _last_json(proc.stdout)
    return value if isinstance(value, dict) else None


def _requirement_lines(lock):
    lines = [line.strip() for line in lock.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line and line[0] not in "#-"]


def _exactly_pinned(lines):
    names = set()
    for line in lines:
        match = re.match(r"[^=<>!~\[;@ ]*", line)
        rest = re.sub(r"^\[[^\]]*\]", "", line[match.end():])
        if rest.startswith("==") and not rest.startswith("==="):
            names.add(_norm(match.group()))
    return names


def _run_command(program, cmd):
    """Return None on success, else the failure reason (without prefix)."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return f"{program} timed out"
    if proc.returncode != 0:
        return _last_stderr_line(proc.stderr) or f"{program} exited {proc.returncode}"
    return None


def _provision_env(repo_root, root, lock, lines, sha, pin):
    env = root / ".hotdocs" / "env" / "python"
    if os.name == "nt":
        interpreter = str(env / "Scripts" / "python.exe")
    else:
        interpreter = str(env / "bin" / "python")
    marker = env / ".lock-sha256"
    marker_text = f"{sha} {platform.python_version()}"
    ready = (
        os.path.isfile(interpreter)
        and os.access(interpreter, os.X_OK)
        and marker.is_file()
        and marker.read_text(encoding="utf-8") == marker_text
    )
    if not ready:
        reason = _run_command("venv", [sys.executable, "-m", "venv", "--clear", str(env)])
        if reason is None:
            reason = _run_command("pip", [
                interpreter, "-m", "pip", "install", "--no-input",
                "--disable-pip-version-check", "-r", str(lock),
            ])
        if reason is not None:
            return _fail(reason, sha)
        marker.write_bytes(marker_text.encode("utf-8"))
    versions = _versions(interpreter, repo_root, str(lock))
    if versions is None:
        return _fail("python version check failed", sha)
    if pin:
        versions["python"] = pin
    pinned = _exactly_pinned(lines)
    missing = sorted(name for name in versions["packages"] if name not in pinned)
    if missing:
        return _fail("requirements.lock does not pin exactly: " + ", ".join(missing), sha)
    return _result(True, "", versions, sha, interpreter)


def provision(repo_root):
    env_dir = repo_root / "environments" / "python"
    lock = env_dir / "requirements.lock"
    has_lock = lock.is_file()
    sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if has_lock else None

    pin_file = env_dir / "python-version"
    pin = pin_file.read_text(encoding="utf-8").strip() if pin_file.is_file() else ""
    version = platform.python_version()
    if pin and not (version == pin or version.startswith(pin + ".")):
        return _fail(f"needs Python {pin}, found {version}", sha)

    if not has_lock:
        versions = _versions(sys.executable, repo_root, "")
        if versions is None:
            return _fail("python version check failed", sha)
        if pin:
            versions["python"] = pin
        return _result(True, "", versions, None, sys.executable)

    lines = _requirement_lines(lock)
    if "pytest" not in {_req_name(line) for line in lines}:
        return _fail("requirements.lock does not pin pytest", sha)

    root = repo_root.absolute()
    env_root = root / ".hotdocs" / "env"
    try:
        env_root.mkdir(parents=True, exist_ok=True)
        handle = open(env_root / "python.lock", "a")
    except OSError as exc:
        return _fail(str(exc), sha)
    try:
        if fcntl is not None:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            except OSError as exc:
                return _fail(str(exc), sha)
        return _provision_env(repo_root, root, lock, lines, sha, pin)
    finally:
        handle.close()


# --- running ----------------------------------------------------------------

def asset_runner(asset_file):
    module = _module_name(asset_file)

    def run(entry, args):
        interpreter = _interpreter()
        try:
            proc = _run_in(asset_file, interpreter,
                           ["-c", _DRIVER, module, entry, json.dumps(args)])
        except OSError:
            raise AssetError(f"cannot start {interpreter}")
        except subprocess.TimeoutExpired:
            raise AssetError("timed out after 30 seconds")
        value = _last_json(proc.stdout)
        if isinstance(value, dict):
            if "v" in value:
                return value["v"]
            raise AssetError(value["e"])
        raise AssetError(
            f"python exited {proc.returncode}: {_last_stderr_line(proc.stderr)}")

    return run


# --- strength ---------------------------------------------------------------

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


def _is_site(node):
    if isinstance(node, ast.Compare):
        return len(node.ops) == 1 and type(node.ops[0]) in _CMP_SWAP
    if isinstance(node, ast.BoolOp):
        return True
    if isinstance(node, ast.BinOp):
        return type(node.op) in _BIN_SWAP
    if isinstance(node, ast.Constant):
        return isinstance(node.value, bool)
    return False


def _toggle(node):
    if isinstance(node, ast.Compare):
        node.ops[0] = _CMP_SWAP[type(node.ops[0])]()
    elif isinstance(node, ast.BoolOp):
        node.op = _BOOL_SWAP[type(node.op)]()
    elif isinstance(node, ast.BinOp):
        node.op = _BIN_SWAP[type(node.op)]()
    else:
        node.value = not node.value


def _file_sites(asset_file, rel):
    tree = ast.parse((asset_file / rel).read_text(encoding="utf-8"))
    sites = []
    for node in ast.walk(tree):
        if not _is_site(node):
            continue
        before = ast.unparse(node)
        _toggle(node)
        after = ast.unparse(node)
        _toggle(node)
        sites.append((node, f"{rel}:{node.lineno}: {before} -> {after}"))
    return tree, sites


def strength_sites(asset_file):
    result = []
    for rel in _python_files(asset_file):
        _, sites = _file_sites(asset_file, rel)
        for index, (_, description) in enumerate(sites):
            result.append({"description": description, "file": rel, "index": index})
    return result


def apply_site(asset_file, site):
    rel = site["file"]
    index = site["index"]
    tree, sites = _file_sites(asset_file, rel)
    if not (0 <= index < len(sites)) or sites[index][1] != site["description"]:
        raise ValueError(f"no such site: {site['description']}")
    _toggle(sites[index][0])
    (asset_file / rel).write_bytes(ast.unparse(tree).encode("utf-8"))


# --- guidance ---------------------------------------------------------------

def guidance():
    return {"generator": "", "test_author": ""}
