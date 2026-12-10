"""Adapter for the ``python`` asset kind (comp-kind-python).

Checks that every Python file of a component's code directory parses,
lists the module's public names, provisions the Python environment the
component's tests run in, runs one function with JSON arguments in a
subprocess, and lists and applies mutation sites.
"""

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
except ImportError:  # not POSIX: no lock is taken
    fcntl = None

KIND = "python"
GATE_VERSION = "kind-python@2.0.0"


class AssetError(Exception):
    """A failure of the code run by ``asset_runner``'s callable, or of its process."""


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

_VERSIONS_PROGRAM = "\n".join([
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

_EXACT_PIN = re.compile(r"(?:\[[^\]]*\])?==(?!=)")


# ---------------------------------------------------------------------------
# The code directory


def _python_files(asset_file):
    """Relative ``/``-joined paths of the code directory's Python files, sorted."""
    names = []
    for path in asset_file.rglob("*.py"):
        rel = path.relative_to(asset_file)
        if "__pycache__" not in rel.parts:
            names.append(rel.as_posix())
    return sorted(names)


def _module_name(asset_file):
    return asset_file.name.replace("-", "_")


def _last_json(text):
    """Decode the last stdout line that is non-empty after stripping; None if it does not decode."""
    lines = [line for line in text.splitlines() if line.strip()]
    try:
        return json.loads(lines[-1])
    except (IndexError, ValueError):
        return None


# ---------------------------------------------------------------------------
# The interpreter


def _interpreter():
    return os.environ.get("HOTDOCS_PYTHON") or sys.executable


def _run_code(asset_file, interpreter, args):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(asset_file)
    return subprocess.run(
        [interpreter, "-c", *args],
        cwd=str(asset_file),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


# ---------------------------------------------------------------------------
# R-KPY-002


def layout_errors(asset_file):
    errors = []
    for rel in _python_files(asset_file):
        try:
            ast.parse((asset_file / rel).read_bytes())
        except (SyntaxError, ValueError) as exc:
            msg = exc.msg if isinstance(exc, SyntaxError) else str(exc)
            line = getattr(exc, "lineno", None) or 0
            errors.append(f"{rel}:{line}: SyntaxError: {msg}")
    return errors


# ---------------------------------------------------------------------------
# R-KPY-003


def surface(asset_file):
    interpreter = _interpreter()
    try:
        proc = _run_code(asset_file, interpreter, [_SURFACE_PROGRAM, _module_name(asset_file)])
    except (OSError, subprocess.TimeoutExpired):
        return {"names": []}
    names = _last_json(proc.stdout)
    if proc.returncode != 0 or not isinstance(names, list):
        names = []
    return {"names": names}


# ---------------------------------------------------------------------------
# R-KPY-004 / R-KPY-005


def _failure(reason, sha):
    return {
        "ok": False,
        "reason": "python environment: " + reason,
        "versions": {},
        "lockfile_sha256": sha,
        "interpreter": None,
    }


def _success(versions, sha, interpreter):
    return {
        "ok": True,
        "reason": "",
        "versions": versions,
        "lockfile_sha256": sha,
        "interpreter": interpreter,
    }


def _normalize(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def _lock_entries(text):
    """(normalized name, text after the name) for each requirement line of a lock."""
    entries = []
    for line in text.splitlines():
        stripped = line.strip()
        # "" is in "#-", so blank lines are skipped along with comments and options.
        if stripped[:1] not in "#-":
            raw = re.split(r"[=<>!~\[;@ ]", stripped, maxsplit=1)[0]
            entries.append((_normalize(raw), stripped[len(raw):]))
    return entries


def _versions(interpreter, repo_root, lock_arg, pin):
    try:
        proc = subprocess.run(
            [interpreter, "-I", "-c", _VERSIONS_PROGRAM, str(repo_root / "gen"), lock_arg],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None
    value = _last_json(proc.stdout)
    if proc.returncode != 0 or not isinstance(value, dict):
        return None
    if pin:
        value["python"] = pin
    return value


def _command(program, command):
    """Run venv or pip; return "" on success, else the failure's reason."""
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return f"{program} timed out"
    if proc.returncode == 0:
        return ""
    lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
    return lines[-1] if lines else f"{program} exited {proc.returncode}"


def _hold_lock(envdir):
    envdir.mkdir(parents=True, exist_ok=True)
    handle = open(envdir / "python.lock", "a")
    if fcntl is not None:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
        except OSError:
            handle.close()
            raise
    return handle


def _provision_locked(root, repo_root, lock, entries, pin, sha):
    env = root / ".hotdocs" / "env" / "python"
    if os.name == "nt":
        interpreter = str(env / "Scripts" / "python.exe")
    else:
        interpreter = str(env / "bin" / "python")
    marker = f"{sha} {platform.python_version()}"
    marker_file = env / ".lock-sha256"
    if (
        not os.access(interpreter, os.X_OK)
        or not marker_file.is_file()
        or marker_file.read_bytes() != marker.encode("utf-8")
    ):
        commands = (
            ("venv", [sys.executable, "-m", "venv", "--clear", str(env)]),
            ("pip", [interpreter, "-m", "pip", "install", "--no-input",
                     "--disable-pip-version-check", "-r", str(lock)]),
        )
        for program, command in commands:
            error = _command(program, command)
            if error:
                return _failure(error, sha)
        marker_file.write_bytes(marker.encode("utf-8"))
    versions = _versions(interpreter, repo_root, str(lock), pin)
    if versions is None:
        return _failure("python version check failed", sha)
    exact = {name for name, rest in entries if _EXACT_PIN.match(rest)}
    missing = sorted(set(versions["packages"]) - exact)
    if missing:
        return _failure("requirements.lock does not pin exactly: " + ", ".join(missing), sha)
    return _success(versions, sha, interpreter)


def provision(repo_root):
    pydir = repo_root / "environments" / "python"
    lock = pydir / "requirements.lock"
    has_lock = lock.is_file()
    sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest() if has_lock else None
    pin_file = pydir / "python-version"
    pin = pin_file.read_text(encoding="utf-8").strip() if pin_file.is_file() else ""
    version = platform.python_version()
    if pin and not (version + ".").startswith(pin + "."):
        return _failure(f"needs Python {pin}, found {version}", sha)

    if not has_lock:
        versions = _versions(sys.executable, repo_root, "", pin)
        if versions is None:
            return _failure("python version check failed", None)
        return _success(versions, None, sys.executable)

    entries = _lock_entries(lock.read_text(encoding="utf-8"))
    if "pytest" not in {name for name, _ in entries}:
        return _failure("requirements.lock does not pin pytest", sha)

    root = repo_root.absolute()
    try:
        handle = _hold_lock(root / ".hotdocs" / "env")
    except OSError as exc:
        return _failure(str(exc), sha)
    with handle:
        return _provision_locked(root, repo_root, lock, entries, pin, sha)


# ---------------------------------------------------------------------------
# R-KPY-006


def asset_runner(asset_file):
    module = _module_name(asset_file)

    def run(entry, args):
        interpreter = _interpreter()
        try:
            proc = _run_code(asset_file, interpreter, [_DRIVER, module, entry, json.dumps(args)])
        except OSError:
            raise AssetError(f"cannot start {interpreter}")
        except subprocess.TimeoutExpired:
            raise AssetError("timed out after 30 seconds")
        result = _last_json(proc.stdout)
        if isinstance(result, dict):
            if "v" in result:
                return result["v"]
            raise AssetError(result["e"])
        lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        raise AssetError(f"python exited {proc.returncode}: {last}")

    return run


# ---------------------------------------------------------------------------
# R-KPY-007 / R-KPY-008


def _toggle(node):
    """Apply a site's change; applying it twice restores the node."""
    if isinstance(node, ast.Compare):
        node.ops = [_CMP_SWAP[type(node.ops[0])]()]
    elif isinstance(node, ast.BoolOp):
        node.op = _BOOL_SWAP[type(node.op)]()
    elif isinstance(node, ast.BinOp):
        node.op = _BIN_SWAP[type(node.op)]()
    else:
        node.value = not node.value


def _site_nodes(tree):
    flush_values = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for keyword in node.keywords:
                if keyword.arg == "flush":
                    flush_values.add(id(keyword.value))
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


def _file_sites(tree, rel):
    """(node, description) for each site of a parsed file, in ast.walk order."""
    sites = []
    for node in _site_nodes(tree):
        before = ast.unparse(node)
        _toggle(node)
        after = ast.unparse(node)
        _toggle(node)
        sites.append((node, f"{rel}:{node.lineno}: {before} -> {after}"))
    return sites


def strength_sites(asset_file):
    result = []
    for rel in _python_files(asset_file):
        tree = ast.parse((asset_file / rel).read_text(encoding="utf-8"))
        for index, (_, description) in enumerate(_file_sites(tree, rel)):
            result.append({"description": description, "file": rel, "index": index})
    return result


def apply_site(asset_file, site):
    path = asset_file / site["file"]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    sites = _file_sites(tree, site["file"])
    index = site["index"]
    if index not in range(len(sites)) or sites[index][1] != site["description"]:
        raise ValueError(f"no such site: {site['description']}")
    _toggle(sites[index][0])
    path.write_bytes(ast.unparse(tree).encode("utf-8"))


# ---------------------------------------------------------------------------
# R-KPY-009


def guidance():
    return {"generator": "", "test_author": ""}
