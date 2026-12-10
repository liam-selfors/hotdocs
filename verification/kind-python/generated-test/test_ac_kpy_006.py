# hotdocs-criterion: sha256:59d0e6e38e13f32c6071a808244388e0846a4f6a56ddc90598f21df952240223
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
S={};Q=sorted(R)
while Q:
 k=Q.pop()
 if k in S or k not in D:continue
 S[k]=D[k].version
 for q in D[k].requires or []:
  if 'extra' not in q.partition(';')[2]:Q.append(n(re.match(r'[A-Za-z0-9._-]*',q.strip()).group()))
print(json.dumps({'python':platform.python_version(),'packages':dict(sorted(S.items()))}))"""


def envinfo(python, root, lock=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock],
        capture_output=True,
        text=True,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1])


def _norm(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def _required_by_other(target, packages):
    """True when some other package in `packages` requires `target`
    through a Requires-Dist whose marker does not mention `extra`."""
    for name in packages:
        if name == target:
            continue
        try:
            requires = importlib.metadata.distribution(name).requires or []
        except importlib.metadata.PackageNotFoundError:
            continue
        for q in requires:
            if "extra" in q.partition(";")[2]:
                continue
            req = _norm(re.match(r"[A-Za-z0-9._-]*", q.strip()).group())
            if req == target:
                return True
    return False


def _has_pytest11(target):
    for dist in importlib.metadata.distributions():
        if _norm(str(dist.metadata["Name"])) != target:
            continue
        if any(e.group == "pytest11" for e in dist.entry_points):
            return True
    return False


def test_ac_kpy_006_provision_without_lock_uses_running_interpreter(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    assert list(tmp_path.iterdir()) == []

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

    versions = result["versions"]
    assert versions["python"] == platform.python_version()

    packages = versions["packages"]
    assert isinstance(packages, dict)
    keys = list(packages.keys())
    assert keys == sorted(keys)
    assert "pytest" in packages
    assert packages["pytest"] == importlib.metadata.version("pytest")

    for tool in ("pip", "setuptools"):
        if tool in packages:
            assert _has_pytest11(tool) or _required_by_other(tool, packages), (
                tool + " is in packages but neither pytest's requirements "
                "nor a pytest11 plugin reach it"
            )

    # Still nothing written after computing the expectation.
    assert list(tmp_path.iterdir()) == []