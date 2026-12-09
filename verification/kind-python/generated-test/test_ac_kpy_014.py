# hotdocs-criterion: sha256:eaefe9fb4b533d2d8dcc5bcd0cd049c3db620590f01902e974a8ef94492c12be
import importlib.metadata
import json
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
S={};Q=sorted(R)
while Q:
 k=Q.pop()
 if k in S or k not in D:continue
 S[k]=D[k].version
 for q in D[k].requires or []:
  if 'extra' not in q.partition(';')[2]:Q.append(n(re.match(r'[A-Za-z0-9._-]*',q.strip()).group()))
print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))"""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def envinfo(python, root, lock=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock],
        capture_output=True,
        text=True,
    )
    lines = [l for l in proc.stdout.splitlines() if l.strip()]
    return json.loads(lines[-1])


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _norm(s):
    return re.sub(r"[-_.]+", "-", s.lower())


def _pyyaml_closure():
    dists = {}
    for d in importlib.metadata.distributions():
        dists.setdefault(_norm(str(d.metadata["Name"])), d)
    seen = set()
    queue = ["pyyaml"]
    while queue:
        k = queue.pop()
        if k in seen or k not in dists:
            continue
        seen.add(k)
        for q in dists[k].requires or []:
            if "extra" not in q.partition(";")[2]:
                queue.append(_norm(re.match(r"[A-Za-z0-9._-]*", q.strip()).group()))
    return seen


def test_ac_kpy_014(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    try:
        pyyaml_version = importlib.metadata.version("PyYAML")
        pyyaml_installed = True
    except importlib.metadata.PackageNotFoundError:
        pyyaml_installed = False
    assert pyyaml_installed, "the criterion needs PyYAML installed in the test Python"

    _write(tmp_path / "gen" / "a" / "a.py", "import os\nfrom . import b\n")
    _write(tmp_path / "gen" / "a" / "__pycache__" / "x.py", "import yaml\n")
    _write(tmp_path / "gen" / "bad.py", "import yaml\ndef (\n")

    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    assert versions == envinfo(sys.executable, tmp_path)
    assert "pyyaml" not in versions["packages"]
    keys1 = set(versions["packages"])

    _write(tmp_path / "gen" / "c" / "c.py", "def f():\n    import yaml.constructor\n")

    result2 = kind_python.provision(tmp_path)
    assert field(result2, "ok") is True
    versions2 = field(result2, "versions")
    assert versions2 == envinfo(sys.executable, tmp_path)
    assert versions2["packages"]["pyyaml"] == pyyaml_version

    keys2 = set(versions2["packages"])
    assert keys1 <= keys2
    assert "pyyaml" in keys2
    expected = keys1 | _pyyaml_closure()
    assert keys2 == expected