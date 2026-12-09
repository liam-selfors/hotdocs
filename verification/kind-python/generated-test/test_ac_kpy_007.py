# hotdocs-criterion: sha256:27856343ef71d09922479b93687920a546ef2a44d316b20e8c62aba35a25f79d
import hashlib

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_lock(root, text):
    lock = root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(text, encoding="utf-8")
    return lock


def test_lock_that_does_not_pin_pytest_fails_before_anything_is_created(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    lock = write_lock(
        tmp_path,
        "# pytest==8.3.0\npytest-cov==5.0.0\n-r other.txt\npytester\n",
    )
    expected_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()

    result = kind_python.provision(tmp_path)

    assert result == {
        "ok": False,
        "reason": "python environment: requirements.lock does not pin pytest",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": expected_sha,
    }
    assert not (tmp_path / ".hotdocs").exists()


def test_lock_directory_that_cannot_be_created_reports_os_error(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    (tmp_path / ".hotdocs").write_text("", encoding="utf-8")
    assert (tmp_path / ".hotdocs").is_file()
    write_lock(tmp_path, "--no-index\npytest==99.0.0\n")

    result = kind_python.provision(tmp_path)

    assert field(result, "ok") is False
    assert field(result, "versions") == {}
    assert field(result, "interpreter") is None
    reason = field(result, "reason")
    assert reason.startswith("python environment: [Errno 20] Not a directory: "), reason