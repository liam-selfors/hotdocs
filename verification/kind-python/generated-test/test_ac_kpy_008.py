# hotdocs-criterion: sha256:c71cce4c1750774574594055ce117e89147a27e7e458506b1448b89d4c65ceb7
import hashlib
import platform
import zipfile
from pathlib import Path

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _lock_path(root):
    return root / "environments" / "python" / "requirements.lock"


def _h(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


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


def expected_versions(python, root, lock):
    # envinfo(python, root, lock) per testing.md needs R-KPY-004's PROGRAM,
    # which this bundle does not include. Its value is determined by the
    # spec: no python-version pin, so "python" is the running interpreter's
    # full version (the venv is built from it); the reachable closure is
    # pytest alone (lock root and pytest root; the offline wheel has no
    # Requires-Dist; no pytest11 entry points; no gen/ under root).
    return {"python": platform.python_version(), "packages": {"pytest": "0.0.1"}}


def test_ac_kpy_008(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    env = tmp_path / ".hotdocs" / "env" / "python"
    interpreter = str(env / "bin" / "python")
    marker = env / ".lock-sha256"
    v = platform.python_version()

    lock = _lock_path(tmp_path)
    lock.parent.mkdir(parents=True, exist_ok=True)

    # Scenario 1: an unsatisfiable offline lock.
    lock.write_text("--no-index\nPyTest==99.0.0\n", encoding="utf-8")
    h = _h(lock)
    result = kind_python.provision(tmp_path)
    assert isinstance(result, dict)
    assert result == {
        "ok": False,
        "reason": "python environment: ERROR: No matching distribution found for PyTest==99.0.0",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": h,
    }
    assert (env / "bin" / "python").exists()
    assert not marker.exists()
    assert (tmp_path / ".hotdocs" / "env" / "python.lock").exists()

    # Scenario 2: the local lock.
    wheels = _build_wheel(tmp_path)
    lock.write_text(
        "--no-index\n--find-links " + str(wheels) + "\npytest==0.0.1\n",
        encoding="utf-8",
    )

    for _ in range(2):
        h = _h(lock)
        result = kind_python.provision(tmp_path)
        assert isinstance(result, dict)
        assert result == {
            "ok": True,
            "reason": "",
            "versions": expected_versions(interpreter, tmp_path, str(lock)),
            "lockfile_sha256": h,
            "interpreter": interpreter,
        }
        assert marker.read_text(encoding="utf-8") == h + " " + v

    marker.write_text("stale")
    h = _h(lock)
    result = kind_python.provision(tmp_path)
    assert result == {
        "ok": True,
        "reason": "",
        "versions": expected_versions(interpreter, tmp_path, str(lock)),
        "lockfile_sha256": h,
        "interpreter": interpreter,
    }
    assert marker.read_text(encoding="utf-8") == h + " " + v