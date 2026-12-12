# hotdocs-criterion: sha256:ed7ece372fe55053ae292b5d2bbdd8591dea6e56a9533ec4ad3fa2f169a060e7
import hashlib
import os
import platform
import zipfile
from pathlib import Path

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def lock_hash(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


def build_wheel(tmp_path):
    wheels = tmp_path / "wheels"
    wheels.mkdir(parents=True, exist_ok=True)
    whl = wheels / "pytest-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(str(whl), "w") as zf:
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


def expected_versions():
    # envinfo(str(env / "bin" / "python"), tmp_path, str(lock)) as the spec
    # determines it here: no python-version pin, so "python" is the
    # interpreter's full version; the reachable closure is pytest (a root,
    # and the lock's only name), whose local wheel requires nothing.
    return {"python": platform.python_version(), "packages": {"pytest": "0.0.1"}}


def test_ac_kpy_008(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    env = tmp_path / ".hotdocs" / "env" / "python"
    interpreter = str(env / "bin" / "python")
    v = platform.python_version()

    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)

    # Part 1: an unsatisfiable lock, offline.
    lock.write_text("--no-index\nPyTest==99.0.0\n", encoding="utf-8")
    h = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": False,
        "reason": "python environment: ERROR: No matching distribution found for PyTest==99.0.0",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": h,
    }
    assert (env / "bin" / "python").exists()
    assert not (env / ".lock-sha256").exists()
    assert (tmp_path / ".hotdocs" / "env" / "python.lock").exists()

    # Part 2: the local lock of testing.md.
    wheels = build_wheel(tmp_path)
    lock.write_text(
        "--no-index\n--find-links " + str(wheels) + "\npytest==0.0.1\n",
        encoding="utf-8",
    )

    for _ in range(2):
        h = lock_hash(lock)
        result = kind_python.provision(tmp_path)
        assert result == {
            "ok": True,
            "reason": "",
            "versions": expected_versions(),
            "lockfile_sha256": h,
            "interpreter": interpreter,
        }
        assert os.path.isabs(field(result, "interpreter"))
        assert (env / ".lock-sha256").read_text(encoding="utf-8") == h + " " + v

    # A stale marker forces a rebuild.
    (env / ".lock-sha256").write_text("stale")
    h = lock_hash(lock)
    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": True,
        "reason": "",
        "versions": expected_versions(),
        "lockfile_sha256": h,
        "interpreter": interpreter,
    }
    assert (env / ".lock-sha256").read_text(encoding="utf-8") == h + " " + v