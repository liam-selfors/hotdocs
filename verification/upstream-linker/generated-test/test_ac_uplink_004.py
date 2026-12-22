# hotdocs-criterion: sha256:36f056a98adc9e535a55cd50e3cfe1cfb75270b615258b9938fdc0c00b2ce81e
import os
import sys

import pytest

import upstream_linker


MESSAGE = "python environment not built: run hotdocs upstream sync"


def _skip_on_windows():
    if sys.platform == "win32":
        pytest.skip("not run on Windows")


def test_no_environments_dir_returns_sys_executable(tmp_path):
    _skip_on_windows()
    repo_root = tmp_path / "proj"
    repo_root.mkdir()
    assert not (repo_root / "environments").exists()

    result = upstream_linker.environment_python(repo_root)

    assert result == sys.executable


def test_lock_without_built_environment_then_built(tmp_path):
    _skip_on_windows()
    repo_root = tmp_path / "proj"
    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("# none\n")

    # Lock exists, no .hotdocs/: raises, and creates nothing.
    assert not (repo_root / ".hotdocs").exists()
    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.environment_python(repo_root)
    assert str(excinfo.value) == MESSAGE
    assert not (repo_root / ".hotdocs").exists()

    # Interpreter path exists as an empty, non-executable file.
    interp = repo_root / ".hotdocs" / "env" / "python" / "bin" / "python"
    interp.parent.mkdir(parents=True)
    interp.write_bytes(b"")
    os.chmod(interp, 0o644)
    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.environment_python(repo_root)
    assert str(excinfo.value) == MESSAGE

    # Now executable: returns the unresolved path string.
    os.chmod(interp, 0o755)
    result = upstream_linker.environment_python(repo_root)
    assert result == str(repo_root / ".hotdocs" / "env" / "python" / "bin" / "python")