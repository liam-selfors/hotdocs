# hotdocs-criterion: sha256:cd8023f9252b7bf267581268351a7441a7e43d1cb0c22730e746fe95a7c37607
import hashlib

import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_lock(tmp_path, text):
    lock = tmp_path / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(text, encoding="utf-8")
    return lock


def test_lock_without_pytest_pin_fails_before_anything_is_created(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    lock = _write_lock(
        tmp_path,
        "# pytest==8.3.0\npytest-cov==5.0.0\n-r other.txt\npytester\n",
    )
    expected_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()

    result = kind_python.provision(tmp_path)

    assert isinstance(result, dict)
    assert result == {
        "ok": False,
        "reason": "python environment: requirements.lock does not pin pytest",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": expected_sha,
    }
    assert not (tmp_path / ".hotdocs").exists()


def test_unwritable_lock_directory_reports_os_error(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    hotdocs = tmp_path / ".hotdocs"
    hotdocs.write_bytes(b"")
    lock = _write_lock(tmp_path, "--no-index\npytest==99.0.0\n")
    expected_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()

    result = kind_python.provision(tmp_path)

    assert field(result, "ok") is False
    assert field(result, "versions") == {}
    assert field(result, "interpreter") is None
    reason = field(result, "reason")
    assert isinstance(reason, str)
    assert reason.startswith("python environment: [Errno 20] Not a directory: "), reason
    assert field(result, "lockfile_sha256") == expected_sha
    assert hotdocs.is_file()