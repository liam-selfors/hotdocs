# hotdocs-criterion: sha256:ad81d9722bc2ac6b31c6c2831c0afeccd7a9a9c38f58829235889c6abf2b6f95
import importlib.metadata
import json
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
print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))
"""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def envinfo(python, root, lock="", upstreams=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock, upstreams],
        capture_output=True,
        text=True,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1])


def test_declared_upstream_is_a_root(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    (tmp_path / "hotdocs.toml").write_text(
        '[[upstream]]\nname = "y"\ndistribution = "PyYAML"\n', encoding="utf-8"
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    assert versions == envinfo(sys.executable, tmp_path, "", "PyYAML")
    assert versions["packages"]["pyyaml"] == importlib.metadata.version("PyYAML")


def test_unparseable_toml_declares_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    (tmp_path / "hotdocs.toml").write_text("upstream = [", encoding="utf-8")
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    assert versions == envinfo(sys.executable, tmp_path)
    assert "pyyaml" not in versions["packages"]


def test_upstreams_in_file_order_skipping_non_strings(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    (tmp_path / "hotdocs.toml").write_text(
        '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
        '[[upstream]]\nname = "a"\ndistribution = "not-installed-xyz"\n\n'
        '[[upstream]]\nname = "b"\n\n'
        '[[upstream]]\nname = "y"\ndistribution = "PyYAML"\n',
        encoding="utf-8",
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    expected = envinfo(sys.executable, tmp_path, "", "not-installed-xyz,PyYAML")
    assert versions == expected
    assert "pyyaml" in versions["packages"]
    assert "not-installed-xyz" not in versions["packages"]


def test_no_hotdocs_toml(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    result = kind_python.provision(tmp_path)
    assert field(result, "versions") == envinfo(sys.executable, tmp_path)