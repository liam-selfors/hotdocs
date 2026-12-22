# hotdocs-criterion: sha256:5b3abd317e2ceb1742e2f3e0e5142a5a39d3a5a8909d4f67a20a903dd8900ecf
import importlib.metadata
import json
import platform
import re
import subprocess
import sys

import kind_python


PROGRAM = r"""import ast,json,pathlib,platform,re,sys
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


def envinfo(python, root, lock="", upstreams=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock, upstreams],
        capture_output=True,
        text=True,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1])


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _norm(s):
    return re.sub(r"[-_.]+", "-", s.lower())


def _pytest_reachable():
    """Names reachable from pytest and pytest11 plugins, following
    non-extra requirements, over installed distributions only."""
    dists = {}
    for d in importlib.metadata.distributions():
        dists.setdefault(_norm(str(d.metadata["Name"])), d)
    roots = {"pytest"} | {
        k for k, d in dists.items()
        if any(e.group == "pytest11" for e in d.entry_points)
    }
    seen = set()
    queue = sorted(roots)
    while queue:
        k = queue.pop()
        if k in seen or k not in dists:
            continue
        seen.add(k)
        for q in dists[k].requires or []:
            if "extra" not in q.partition(";")[2]:
                queue.append(_norm(re.match(r"[A-Za-z0-9._-]*", q.strip()).group()))
    return seen


def test_ac_kpy_006_provision_without_lock(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    assert not (tmp_path / "environments" / "python" / "requirements.lock").exists()
    assert not (tmp_path / "gen").exists()

    result = kind_python.provision(tmp_path)

    # tmp_path is still empty afterwards
    assert list(tmp_path.iterdir()) == []

    expected_versions = envinfo(sys.executable, tmp_path)
    assert expected_versions["python"] == platform.python_version()

    assert isinstance(result, dict)
    assert result == {
        "ok": True,
        "reason": "",
        "versions": expected_versions,
        "lockfile_sha256": None,
        "interpreter": sys.executable,
    }

    versions = field(result, "versions")
    assert versions["python"] == platform.python_version()

    packages = versions["packages"]
    assert isinstance(packages, dict)
    keys = list(packages.keys())
    assert keys == sorted(keys)
    assert "pytest" in packages
    assert packages["pytest"] == importlib.metadata.version("pytest")

    reachable = _pytest_reachable()
    for name in ("pip", "setuptools"):
        if name not in reachable:
            assert name not in packages

    # still empty after everything
    assert list(tmp_path.iterdir()) == []