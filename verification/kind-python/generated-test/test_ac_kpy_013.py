# hotdocs-criterion: sha256:d38bb62d8373bfb067b341ede694c7e1fb1e5f95e9ae7a0c4866153b7c5f2c7c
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
if sys.argv[3:]:R|={n(x) for x in sys.argv[3].split(',') if x}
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


def envinfo(python, root, lock="", upstreams=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock, upstreams],
        capture_output=True,
        text=True,
    )
    lines = [l for l in proc.stdout.splitlines() if l.strip()]
    return json.loads(lines[-1])


def _pin_file(root):
    return root / "environments" / "python" / "python-version"


def _lock_file(root):
    return root / "environments" / "python" / "requirements.lock"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_matching_minor_pin_and_exact_pin(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    mm = "%d.%d" % sys.version_info[:2]

    _write(_pin_file(tmp_path), mm + "\n")
    assert not _lock_file(tmp_path).exists()

    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    assert field(result, "reason") == ""
    assert field(result, "interpreter") == sys.executable
    versions = field(result, "versions")
    assert versions["python"] == mm
    expected = envinfo(sys.executable, tmp_path)
    assert versions["packages"] == expected["packages"]

    _write(_pin_file(tmp_path), pv)
    result2 = kind_python.provision(tmp_path)
    assert field(result2, "ok") is True
    assert field(result2, "versions")["python"] == pv


def test_text_prefix_pin_is_not_version_prefix(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    _write(_pin_file(tmp_path), "3.1\n")
    assert not _lock_file(tmp_path).exists()

    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": False,
        "reason": "python environment: needs Python 3.1, found " + pv,
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }


def test_mismatched_pin_with_lock_creates_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    _write(_pin_file(tmp_path), "2.7")
    lock = _lock_file(tmp_path)
    _write(lock, "--no-index\npytest==8.0.0\n")
    lock_bytes = lock.read_bytes()

    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": False,
        "reason": "python environment: needs Python 2.7, found " + pv,
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": "sha256:" + hashlib.sha256(lock_bytes).hexdigest(),
    }
    assert not (tmp_path / ".hotdocs").exists()