# hotdocs-criterion: sha256:eacb9f30897c0514b05bb3f0350776ddffd95d523e5e74d9fdb2bb47beac3715
import hashlib
import platform
import sys
import zipfile

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def build_wheel(tmp_path):
    wheels = tmp_path / "wheels"
    wheels.mkdir(parents=True, exist_ok=True)
    wheel = wheels / "pytest-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as zf:
        zf.writestr(
            "pytest-0.0.1.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: pytest\nVersion: 0.0.1\n",
        )
        zf.writestr(
            "pytest-0.0.1.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        zf.writestr("pytest-0.0.1.dist-info/RECORD", "")
    return wheel


def lock_hash(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


def test_ac_kpy_015(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    build_wheel(tmp_path)
    env = tmp_path / ".hotdocs" / "env" / "python"
    py = str(env / "bin" / "python")
    v = platform.python_version()

    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)

    # 1. A lock that pins pytest, but not exactly.
    lock.write_text(
        f"--no-index\n--find-links {tmp_path / 'wheels'}\npytest>=0.0.1\n",
        encoding="utf-8",
    )
    h = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert isinstance(result, dict)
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

    # 2. The lock rewritten to pin pytest exactly, with case, comment and marker.
    lock.write_text(
        f"--no-index\n--find-links {tmp_path / 'wheels'}\n# pinned\nPyTest==0.0.1 ; python_version >= '3'\n",
        encoding="utf-8",
    )
    h2 = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")
    assert field(result, "interpreter") == py
    assert field(result, "versions") == {
        "python": v,
        "packages": {"pytest": "0.0.1"},
    }
    assert field(result, "lockfile_sha256") == h2

    # 3. Same lock, with a python-version pin at major.minor.
    pin_file = tmp_path / "environments" / "python" / "python-version"
    pin_file.write_text("%d.%d\n" % sys.version_info[:2], encoding="utf-8")
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")
    assert field(result, "versions")["python"] == "%d.%d" % sys.version_info[:2]