"""Upstream linker: [[upstream]] configuration, environment lookup and shims (D415)."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml


class UpstreamError(Exception):
    pass


_NAME_RE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_QID_RE = re.compile(r"([a-z][a-z0-9]*(?:-[a-z0-9]+)*):comp-([a-z0-9]+(?:-[a-z0-9]+)*)")

_USAGE = "usage: hotdocs upstream sync [--repo-root=<dir>]"

_PROGRAM = "\n".join([
    "import json,sys",
    "import importlib.metadata as m",
    "from pathlib import Path",
    "o=[]",
    "for name,dist in json.loads(sys.argv[1]):",
    " try:d=m.distribution(dist)",
    " except m.PackageNotFoundError:o.append({'name':name,'error':'missing'});continue",
    " e=[x for x in d.entry_points if x.group=='hotdocs.projects']",
    " if len(e)!=1:o.append({'name':name,'error':'entry_points','count':len(e)});continue",
    " try:o.append({'name':name,'version':d.version,'root':str(Path(e[0].load()()).resolve())})",
    " except Exception as x:o.append({'name':name,'error':'load','detail':type(x).__name__+': '+str(x)})",
    "print(json.dumps(o))",
])


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def load_upstreams(repo_root):
    path = Path(repo_root) / "hotdocs.toml"
    if not path.is_file():
        return []
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise UpstreamError(f"hotdocs.toml is not valid TOML: {exc}")
    if "upstream" not in data:
        return []
    entries = data["upstream"]
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise UpstreamError("hotdocs.toml: upstream must be a list of [[upstream]] tables")
    result = []
    seen = set()
    for n, entry in enumerate(entries, start=1):
        if (set(entry.keys()) != {"name", "distribution"}
                or not isinstance(entry["name"], str) or not entry["name"]
                or not isinstance(entry["distribution"], str) or not entry["distribution"]):
            raise UpstreamError(
                f"hotdocs.toml: upstream entry {n} needs exactly a name and a distribution")
        name = entry["name"]
        if not _NAME_RE.fullmatch(name) or name == "hotdocs":
            raise UpstreamError(f"hotdocs.toml: upstream name '{name}' is not valid")
        if name in seen:
            raise UpstreamError(f"hotdocs.toml: upstream '{name}' is declared twice")
        seen.add(name)
        result.append({"name": name, "distribution": entry["distribution"]})
    return result


def _frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i] == "---":
            try:
                data = yaml.safe_load("\n".join(lines[1:i]))
            except yaml.YAMLError:
                return None
            return data if isinstance(data, dict) else None
    return None


def qualified_dependencies(repo_root):
    comps = Path(repo_root) / "specs" / "components"
    if not comps.is_dir():
        return {}
    found = {}
    for d in sorted(comps.iterdir(), key=lambda p: p.name):
        cm = d / "component.md"
        if not cm.is_file():
            continue
        fm = _frontmatter(cm)
        if fm is None:
            continue
        deps = fm.get("depends_on")
        if not isinstance(deps, list):
            continue
        rel = f"specs/components/{d.name}/component.md"
        for dep in deps:
            if isinstance(dep, str) and ":" in dep:
                found.setdefault(dep, set()).add(rel)
    return {k: sorted(found[k]) for k in sorted(found)}


def environment_python(repo_root):
    repo_root = Path(repo_root)
    lock = repo_root / "environments" / "python" / "requirements.lock"
    if lock.is_file():
        base = repo_root / ".hotdocs" / "env" / "python"
        if os.name == "nt":
            py = base / "Scripts" / "python.exe"
        else:
            py = base / "bin" / "python"
        if not (py.is_file() and os.access(py, os.X_OK)):
            raise UpstreamError("python environment not built: run hotdocs upstream sync")
        return str(py)
    return sys.executable


def _last_line(text):
    if text is None:
        return None
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else None


def resolve(repo_root):
    repo_root = Path(repo_root)
    ups = load_upstreams(repo_root)
    if not ups:
        return {}
    py = environment_python(repo_root)
    arg = json.dumps([[u["name"], u["distribution"]] for u in ups])
    try:
        proc = subprocess.run([py, "-I", "-c", _PROGRAM, arg],
                              capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise UpstreamError(f"upstream lookup failed: {_last_line(exc.stderr) or 'no output'}")
    except OSError:
        raise UpstreamError("upstream lookup failed: no output")
    data = None
    if proc.returncode == 0:
        line = _last_line(proc.stdout)
        if line is not None:
            try:
                data = json.loads(line)
            except ValueError:
                data = None
    if not isinstance(data, list):
        raise UpstreamError(f"upstream lookup failed: {_last_line(proc.stderr) or 'no output'}")
    by_name = {item["name"]: item for item in data}
    result = {}
    for u in ups:
        name, dist = u["name"], u["distribution"]
        item = by_name[name]
        error = item.get("error")
        if error == "missing":
            raise UpstreamError(
                f"upstream {name}: {dist} is not installed in the python environment")
        if error == "entry_points":
            if item["count"] == 0:
                raise UpstreamError(
                    f"upstream {name}: {dist} declares no hotdocs.projects entry point")
            raise UpstreamError(
                f"upstream {name}: {dist} declares {item['count']} hotdocs.projects entry points")
        if error == "load":
            raise UpstreamError(
                f"upstream {name}: {dist}'s hotdocs.projects entry point failed: {item['detail']}")
        root = Path(item["root"])
        if not (root / "gen").is_dir():
            raise UpstreamError(f"upstream {name}: tool root {item['root']} has no gen/")
        if not (root / "specs").is_dir():
            raise UpstreamError(f"upstream {name}: tool root {item['root']} has no specs/")
        result[name] = {"distribution": dist, "version": item["version"], "root": root}
    return result


def shim_path(qualified_id):
    m = _QID_RE.fullmatch(qualified_id)
    if not m:
        raise ValueError(f"{qualified_id} is not <upstream>:comp-<slug>")
    name, slug = m.group(1), m.group(2)
    return f"gen/{name}--{slug}/{name.replace('-', '_')}__{slug.replace('-', '_')}.py"


def shim_source(name, distribution, slug):
    slug_ = slug.replace("-", "_")
    message = json.dumps(
        f"{name}:comp-{slug} needs {distribution} installed, with one hotdocs.projects entry point")
    lines = [
        f"# hotdocs upstream shim (D415): {name}:comp-{slug} from the installed",
        f"# distribution {distribution}. Generated by `hotdocs upstream sync`;",
        "# never edit by hand.",
        "import importlib.metadata as _m",
        "import importlib.util as _u",
        "from pathlib import Path as _P",
        "",
        "try:",
        "    _EPS = [e for e in _m.distribution(" + json.dumps(distribution) + ").entry_points",
        '            if e.group == "hotdocs.projects"]',
        "except _m.PackageNotFoundError:",
        "    _EPS = []",
        "if len(_EPS) != 1:",
        "    raise ImportError(" + message + ")",
        '_CODE = _P(_EPS[0].load()()).resolve() / "gen" / "' + slug + '"',
        '_FILE = _CODE / "' + slug_ + '.py"',
        "if not _FILE.is_file():",
        '    _FILE = _CODE / "' + slug_ + '" / "__init__.py"',
        '_SPEC = _u.spec_from_file_location("' + slug_ + '", _FILE)',
        "_MOD = _u.module_from_spec(_SPEC)",
        "_SPEC.loader.exec_module(_MOD)",
        'globals().update({k: v for k, v in vars(_MOD).items() if not k.startswith("__")})',
    ]
    return "\n".join(lines) + "\n"


def _shim_dirs(repo_root):
    gen = repo_root / "gen"
    if not gen.is_dir():
        return []
    return sorted(p.name for p in gen.iterdir() if p.is_dir() and "--" in p.name)


def _unusable_message(qid, declared):
    m = _QID_RE.fullmatch(qid)
    if not m:
        return f"{qid} is not <upstream>:comp-<slug>"
    if m.group(1) not in declared:
        return f"{qid}: hotdocs.toml declares no upstream {m.group(1)}"
    return None


def _expected_shims(q, declared):
    expected = {}
    for qid in q:
        m = _QID_RE.fullmatch(qid)
        if m and m.group(1) in declared:
            name, slug = m.group(1), m.group(2)
            expected[shim_path(qid)] = shim_source(name, declared[name]["distribution"], slug)
    return expected


def check(repo_root):
    repo_root = Path(repo_root)
    try:
        ups = load_upstreams(repo_root)
    except UpstreamError as exc:
        return [{"file": "hotdocs.toml", "message": str(exc)}]
    q = qualified_dependencies(repo_root)
    shim_dirs = _shim_dirs(repo_root)
    if not ups and not q and not shim_dirs:
        return []
    declared = {u["name"]: u for u in ups}
    findings = []
    usable = []
    for qid, files in q.items():
        msg = _unusable_message(qid, declared)
        if msg is None:
            m = _QID_RE.fullmatch(qid)
            usable.append((qid, m.group(1), m.group(2), files))
            continue
        for f in files:
            findings.append({"file": f, "message": msg})
    if ups:
        try:
            resolved = resolve(repo_root)
        except UpstreamError as exc:
            findings.append({"file": "hotdocs.toml", "message": str(exc)})
        else:
            for qid, name, slug, files in usable:
                info = resolved[name]
                cm = Path(info["root"]) / "specs" / "components" / slug / "component.md"
                ok = False
                if cm.is_file():
                    fm = _frontmatter(cm)
                    ok = fm is not None and fm.get("id") == f"comp-{slug}"
                if not ok:
                    msg = (f"{qid}: {info['distribution']} {info['version']} "
                           f"has no component comp-{slug}")
                    for f in files:
                        findings.append({"file": f, "message": msg})
            comps = repo_root / "specs" / "components"
            if comps.is_dir():
                project = sorted(d.name for d in comps.iterdir()
                                 if (d / "component.md").is_file())
                for d in project:
                    for u in ups:
                        other = (Path(resolved[u["name"]]["root"]) / "specs" / "components"
                                 / d / "component.md")
                        if other.is_file():
                            findings.append({
                                "file": f"specs/components/{d}/component.md",
                                "message": f"component slug '{d}' is also a component "
                                           f"of upstream {u['name']}",
                            })
    expected = _expected_shims(q, declared)
    for path in sorted(expected):
        p = repo_root / path
        if not (p.is_file() and p.read_bytes() == expected[path].encode("utf-8")):
            findings.append({"file": path, "message": "run hotdocs upstream sync"})
    expected_dirs = {path.split("/")[1] for path in expected}
    for name in shim_dirs:
        if name not in expected_dirs:
            findings.append({"file": f"gen/{name}", "message": "run hotdocs upstream sync"})
    return findings


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent.parent


def _load_kind_python(repo_root):
    base = repo_root / "gen" / "kind-python"
    if not base.is_dir():
        base = _tool_root() / "gen" / "kind-python"
    spec = importlib.util.spec_from_file_location("kind_python", base / "kind_python.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["kind_python"] = module
    spec.loader.exec_module(module)
    return module


def sync(repo_root):
    repo_root = Path(repo_root)
    ups = load_upstreams(repo_root)
    lock = repo_root / "environments" / "python" / "requirements.lock"
    if lock.is_file():
        kind_python = _load_kind_python(repo_root)
        res = kind_python.provision(repo_root)
        if not _get(res, "ok"):
            raise UpstreamError(_get(res, "reason"))
    if ups:
        resolve(repo_root)
    declared = {u["name"]: u for u in ups}
    q = qualified_dependencies(repo_root)
    for qid in q:
        msg = _unusable_message(qid, declared)
        if msg is not None:
            raise UpstreamError(msg)
    expected = _expected_shims(q, declared)
    written = []
    for path in sorted(expected):
        data = expected[path].encode("utf-8")
        p = repo_root / path
        if p.is_file() and p.read_bytes() == data:
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        written.append(path)
    expected_dirs = {path.split("/")[1] for path in expected}
    removed = []
    for name in _shim_dirs(repo_root):
        if name not in expected_dirs:
            shutil.rmtree(repo_root / "gen" / name)
            removed.append(f"gen/{name}")
    return {"written": sorted(written), "removed": sorted(removed)}


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] != "upstream":
        return _usage_error("expected 'upstream'")
    if len(argv) < 2 or argv[1] != "sync":
        return _usage_error("expected 'sync'")
    repo = "."
    i = 2
    while i < len(argv):
        arg = argv[i]
        if arg.startswith("--repo-root="):
            repo = arg[len("--repo-root="):]
            i += 1
        elif arg == "--repo-root":
            if i + 1 >= len(argv):
                return _usage_error("--repo-root needs a value")
            repo = argv[i + 1]
            i += 2
        else:
            return _usage_error(f"unknown argument {arg}")
    repo_root = Path(repo)
    try:
        result = sync(repo_root)
    except UpstreamError as exc:
        print(f"upstream sync: {exc}", file=sys.stderr)
        return 3
    for path in result["written"]:
        print(f"wrote {path}")
    for path in result["removed"]:
        print(f"removed {path}")
    print(f"upstream shims: {len(qualified_dependencies(repo_root))} current")
    return 0
