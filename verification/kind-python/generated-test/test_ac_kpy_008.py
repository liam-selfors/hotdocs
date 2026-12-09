# hotdocs-criterion: sha256:02dec60a97efbb9a8be8f8ba21fc73ace5118a4c953b99407f912f5a34c79ab5
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_program():
    """R-KPY-004's environment program, copied exactly from the spec.

    The bundle does not carry R-KPY-004's text, so it is read from the
    spec unit file next to the tool's own `gen/` when that is present.
    Returns None when it cannot be found.
    """
    here = Path(kind_python.__file__).resolve()
    for parent in here.parents:
        req = parent / "specs" / "components" / "kind-python" / "requirements"
        if req.is_dir():
            for candidate in sorted(req.glob("R-KPY-004*.md")):
                text = candidate.read_text(encoding="utf-8")
                blocks = re.findall(r"```(?:python|py)?\n(.*?)```", text, re.S)
                best = None
                for block in blocks:
                    lines = block.rstrip("\n").split("\n")
                    if len(lines) == 25:
                        return block
                    if best is None or len(lines) > len(best.split("\n")):
                        best = block
                if best is not None:
                    return best
    return None


PROGRAM = _load_program()


def envinfo(python, root, lock=""):
    proc = subprocess.run(
        [python, "-I", "-c", PROGRAM, str(root / "gen"), lock],
        capture_output=True,
        text=True,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1])


def lock_hash(lock):
    return "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()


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


def check_ok(result, env, tmp_path, lock):
    interpreter = str(env / "bin" / "python")
    assert isinstance(result, dict)
    assert set(result.keys()) == {
        "ok",
        "reason",
        "versions",
        "lockfile_sha256",
        "interpreter",
    }
    assert field(result, "ok") is True
    assert field(result, "reason") == ""
    assert field(result, "lockfile_sha256") == lock_hash(lock)
    assert field(result, "interpreter") == interpreter
    versions = field(result, "versions")
    if PROGRAM is not None:
        expected = envinfo(interpreter, tmp_path, str(lock))
        assert result == {
            "ok": True,
            "reason": "",
            "versions": expected,
            "lockfile_sha256": lock_hash(lock),
            "interpreter": interpreter,
        }
    else:
        # R-KPY-004's program is not reachable here: check what it must give.
        assert versions["python"] == platform.python_version()
        assert versions["packages"].get("pytest") == "0.0.1"
        assert list(versions["packages"]) == sorted(versions["packages"])


@pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX layout")
def test_ac_kpy_008(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    env = tmp_path / ".hotdocs" / "env" / "python"
    v = platform.python_version()
    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)

    # A lock pip cannot satisfy offline.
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

    # The local lock of testing.md.
    build_wheel(tmp_path)
    lock.write_text(
        "--no-index\n--find-links " + str(tmp_path / "wheels") + "\npytest==0.0.1\n",
        encoding="utf-8",
    )
    h = lock_hash(lock)

    first = kind_python.provision(tmp_path)
    check_ok(first, env, tmp_path, lock)
    assert (env / ".lock-sha256").read_text(encoding="utf-8") == h + " " + v

    second = kind_python.provision(tmp_path)
    check_ok(second, env, tmp_path, lock)
    assert second == first
    assert (env / ".lock-sha256").read_text(encoding="utf-8") == h + " " + v

    # A stale marker rebuilds the environment.
    (env / ".lock-sha256").write_text("stale")
    third = kind_python.provision(tmp_path)
    check_ok(third, env, tmp_path, lock)
    assert third == first
    assert (env / ".lock-sha256").read_text(encoding="utf-8") == h + " " + v