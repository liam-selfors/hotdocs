# hotdocs-criterion: sha256:561a982658f5bfefe3a4c15cc93b2c6842b0a15a4de95adec2a25ff208978100
import hashlib
import os
import platform
import sys
import zipfile

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def build_wheel(tmp_path):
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


def lock_hash(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


def test_ac_kpy_015(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    build_wheel(tmp_path)
    env = tmp_path / ".hotdocs" / "env" / "python"
    if os.name == "nt":
        py = str(env / "Scripts" / "python.exe")
    else:
        py = str(env / "bin" / "python")
    v = platform.python_version()

    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)

    # Scenario 1: pytest pinned by a range, not exactly.
    lock.write_text(
        "--no-index\n--find-links " + str(tmp_path / "wheels") + "\npytest>=0.0.1\n",
        encoding="utf-8",
    )
    h = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": False,
        "reason": "python environment: requirements.lock does not pin exactly: pytest",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": h,
    }
    marker = env / ".lock-sha256"
    assert marker.read_text(encoding="utf-8") == h + " " + v

    # Scenario 2: exact pin with odd casing, a comment and a marker.
    lock.write_text(
        "--no-index\n--find-links "
        + str(tmp_path / "wheels")
        + "\n# pinned\nPyTest==0.0.1 ; python_version >= '3'\n",
        encoding="utf-8",
    )
    h = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    versions = field(result, "versions")
    assert versions["packages"] == {"pytest": "0.0.1"}
    assert versions == {"python": v, "packages": {"pytest": "0.0.1"}}
    assert field(result, "lockfile_sha256") == h
    assert field(result, "interpreter") == py

    # Scenario 3: same lock plus a python-version pin.
    pin = "%d.%d" % sys.version_info[:2]
    (tmp_path / "environments" / "python" / "python-version").write_text(
        pin + "\n", encoding="utf-8"
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True
    assert field(result, "versions")["python"] == pin