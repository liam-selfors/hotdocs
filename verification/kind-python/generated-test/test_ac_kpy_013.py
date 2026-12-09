# hotdocs-criterion: sha256:065154784abc4669fe4db917f37126e28c1bd2addad08a16f8d38d9fb890108a
import hashlib
import json
import platform
import subprocess
import sys

import kind_python


PROGRAM = "\n".join([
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


def _pin_file(root):
    p = root / "environments" / "python" / "python-version"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _as_dict(result):
    if isinstance(result, dict):
        return dict(result)
    return {k: field(result, k) for k in
            ("ok", "reason", "versions", "lockfile_sha256", "interpreter")}


def test_pin_matching_major_minor_and_full(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    mm = "%d.%d" % sys.version_info[:2]
    pin = _pin_file(tmp_path)
    pin.write_text(mm + "\n", encoding="utf-8")

    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    assert field(result, "reason") == ""
    assert field(result, "interpreter") == sys.executable
    versions = field(result, "versions")
    assert versions["python"] == mm
    assert versions["packages"] == envinfo(sys.executable, tmp_path)["packages"]

    pin.write_text(pv, encoding="utf-8")
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    assert field(result, "versions")["python"] == pv


def test_pin_prefix_of_text_but_not_version_fails(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    _pin_file(tmp_path).write_text("3.1\n", encoding="utf-8")

    result = kind_python.provision(tmp_path)
    assert _as_dict(result) == {
        "ok": False,
        "reason": "python environment: needs Python 3.1, found " + pv,
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }


def test_pin_mismatch_with_lock_reports_hash_and_creates_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    pv = platform.python_version()
    _pin_file(tmp_path).write_text("2.7", encoding="utf-8")
    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.write_text("--no-index\npytest==8.0.0\n", encoding="utf-8")
    expected_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()

    result = kind_python.provision(tmp_path)
    assert _as_dict(result) == {
        "ok": False,
        "reason": "python environment: needs Python 2.7, found " + pv,
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": expected_sha,
    }
    assert not (tmp_path / ".hotdocs").exists()