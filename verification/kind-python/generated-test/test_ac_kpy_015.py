# hotdocs-criterion: sha256:f52bece7c08d7f500baf43bc827fc9620ec2feaf636e41d150bac4a42e901ac2
"""AC-KPY-015: the exact-pin control (D411), offline, with a local lock.

Covers: R-KPY-005

Note: the testing spec's `envinfo` helper needs R-KPY-004's 25-line
environment program copied exactly, and that program is not part of
this criterion's bundle. This test therefore asserts the value that
program yields here instead: the running interpreter's full version
(no pin) and `{"pytest": "0.0.1"}` as packages. `tmp_path / "gen"`
does not exist, nothing in the new environment has a `pytest11`
entry point, and the lock lists only `pytest`, so `pytest` is the
only root.
"""

import hashlib
import platform
import sys
import zipfile

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _build_wheel(tmp_path):
    wheels = tmp_path / "wheels"
    wheels.mkdir(parents=True, exist_ok=True)
    whl = wheels / "pytest-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(whl, "w") as zf:
        zf.writestr(
            "pytest-0.0.1.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: pytest\nVersion: 0.0.1\n",
        )
        zf.writestr(
            "pytest-0.0.1.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        zf.writestr("pytest-0.0.1.dist-info/RECORD", "")
    return wheels


def _lock_hash(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


def test_ac_kpy_015(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    _build_wheel(tmp_path)
    env = tmp_path / ".hotdocs" / "env" / "python"
    py = str(env / "bin" / "python")
    v = platform.python_version()

    lock_dir = tmp_path / "environments" / "python"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = lock_dir / "requirements.lock"

    # Scenario 1: a lock that names pytest but does not pin it exactly.
    lock.write_text(
        f"--no-index\n--find-links {tmp_path / 'wheels'}\npytest>=0.0.1\n",
        encoding="utf-8",
    )
    h = _lock_hash(lock)

    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": False,
        "reason": "python environment: requirements.lock does not pin exactly: pytest",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": h,
    }
    marker = env / ".lock-sha256"
    assert marker.is_file()
    assert marker.read_text(encoding="utf-8") == h + " " + v

    # Scenario 2: the lock rewritten to pin pytest exactly, with a
    # comment, mixed-case name and an environment marker.
    lock.write_text(
        f"--no-index\n--find-links {tmp_path / 'wheels'}\n# pinned\nPyTest==0.0.1 ; python_version >= '3'\n",
        encoding="utf-8",
    )
    h2 = _lock_hash(lock)

    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    assert field(result, "reason") == ""
    assert field(result, "interpreter") == py
    assert field(result, "lockfile_sha256") == h2
    versions = field(result, "versions")
    assert versions == {"python": v, "packages": {"pytest": "0.0.1"}}
    assert versions["packages"] == {"pytest": "0.0.1"}
    assert marker.read_text(encoding="utf-8") == h2 + " " + v

    # Scenario 3: the same lock plus a python-version pin.
    pin = "%d.%d" % sys.version_info[:2]
    (lock_dir / "python-version").write_text(
        "%d.%d\n" % sys.version_info[:2], encoding="utf-8"
    )

    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    assert versions["python"] == pin
    assert versions["packages"] == {"pytest": "0.0.1"}