# hotdocs-criterion: sha256:2016117768a6a6fbc5018ccfb216db37321503ecd049be6acc3f6fccdc296e6f
import hashlib
import platform
import subprocess
import sys

import pytest

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SHA = "0123456789" * 4
TOML = '[[upstream]]\nname = "up"\ndistribution = "UpFoo"\n'
REASON = "python environment: requirements.lock does not pin exactly: upfoo"


@pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX only")
def test_ac_kpy_018(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    env = tmp_path / ".hotdocs" / "env" / "python"
    env.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
    )
    py = str(env / "bin" / "python")
    site = next((env / "lib").glob("python*")) / "site-packages"

    pytest_meta = site / "pytest-0.0.1.dist-info" / "METADATA"
    pytest_meta.parent.mkdir(parents=True, exist_ok=True)
    pytest_meta.write_text(
        "Metadata-Version: 2.1\nName: pytest\nVersion: 0.0.1\n", encoding="utf-8"
    )
    upfoo_meta = site / "upfoo-1.2.dist-info" / "METADATA"
    upfoo_meta.parent.mkdir(parents=True, exist_ok=True)
    upfoo_meta.write_text(
        "Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n", encoding="utf-8"
    )

    toml_path = tmp_path / "hotdocs.toml"
    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)

    def write_lock(text):
        lock.write_text(text, encoding="utf-8")
        h = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()
        (env / ".lock-sha256").write_text(
            h + " " + platform.python_version(), encoding="utf-8"
        )

    # Scenario 1: declared upstream pinned to a full commit
    toml_path.write_text(TOML, encoding="utf-8")
    write_lock(
        "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@" + SHA + "\n"
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")
    assert field(result, "interpreter") == py
    assert field(result, "versions")["packages"] == {"pytest": "0.0.1", "upfoo": "1.2"}

    # Scenario 2: same lock, no hotdocs.toml
    toml_path.unlink()
    write_lock(
        "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@" + SHA + "\n"
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is False
    assert field(result, "reason") == REASON

    # Scenario 3: declared upstream pinned to a branch name
    toml_path.write_text(TOML, encoding="utf-8")
    write_lock("pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@main\n")
    result = kind_python.provision(tmp_path)
    assert field(result, "reason") == REASON

    # Scenario 4: declared upstream pinned to a 39-character commit prefix
    toml_path.write_text(TOML, encoding="utf-8")
    write_lock(
        "pytest==0.0.1\nupfoo @ git+https://example.invalid/up.git@"
        + SHA[:39]
        + "\n"
    )
    result = kind_python.provision(tmp_path)
    assert field(result, "reason") == REASON

    # Scenario 5: declared upstream pinned with ==
    toml_path.write_text(TOML, encoding="utf-8")
    write_lock("pytest==0.0.1\nupfoo==1.2\n")
    result = kind_python.provision(tmp_path)
    assert field(result, "ok") is True, field(result, "reason")