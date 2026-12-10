# hotdocs-criterion: sha256:6fe5c8d2b2bb1e3741f7e4f2699fe901d7ef8550db3255bac6d51a3a59cc3f2b
import hashlib
import json
import platform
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
print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))
"""


def envinfo(python, root, lock=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock],
        capture_output=True,
        text=True,
    )
    lines = [l for l in proc.stdout.splitlines() if l.strip()]
    return json.loads(lines[-1])


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    return {
        k: getattr(value, k)
        for k in ("ok", "reason", "versions", "lockfile_sha256", "interpreter")
    }


def pv():
    return platform.python_version()


def mm():
    return "%d.%d" % sys.version_info[:2]


def write_pin(root, text):
    pin = root / "environments" / "python" / "python-version"
    pin.parent.mkdir(parents=True, exist_ok=True)
    pin.write_text(text, encoding="utf-8")
    return pin


def test_pin_major_minor_matches(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    write_pin(tmp_path, mm() + "\n")

    result = kind_python.provision(tmp_path)

    assert field(result, "ok") is True
    assert field(result, "reason") == ""
    assert field(result, "interpreter") == sys.executable
    versions = field(result, "versions")
    assert versions["python"] == mm()
    assert versions["packages"] == envinfo(sys.executable, tmp_path)["packages"]


def test_pin_full_version_matches(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    write_pin(tmp_path, pv())

    result = kind_python.provision(tmp_path)

    assert field(result, "ok") is True
    assert field(result, "versions")["python"] == pv()


def test_pin_text_prefix_but_not_version_prefix_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    write_pin(tmp_path, "3.1\n")

    result = kind_python.provision(tmp_path)

    assert as_dict(result) == {
        "ok": False,
        "reason": "python environment: needs Python 3.1, found " + pv(),
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }


def test_pin_mismatch_with_lock_fails_before_creating_anything(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    write_pin(tmp_path, "2.7")
    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("--no-index\npytest==8.0.0\n", encoding="utf-8")
    lock_bytes = lock.read_bytes()

    result = kind_python.provision(tmp_path)

    assert as_dict(result) == {
        "ok": False,
        "reason": "python environment: needs Python 2.7, found " + pv(),
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": "sha256:" + hashlib.sha256(lock_bytes).hexdigest(),
    }
    assert not (tmp_path / ".hotdocs").exists()