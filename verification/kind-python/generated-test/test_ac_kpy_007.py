# hotdocs-criterion: sha256:5decc1be3265dd706c6973f5e9095218fe03e9ccf95f3b96bfc93263f8857c06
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

    assert result == {
        "ok": False,
        "reason": "python environment: requirements.lock does not pin pytest",
        "versions": {},
        "interpreter": None,
        "lockfile_sha256": expected_sha,
    }
    assert not (tmp_path / ".hotdocs").exists()


def test_hotdocs_regular_file_makes_lock_directory_creation_fail(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    (tmp_path / ".hotdocs").write_bytes(b"")
    lock = _write_lock(tmp_path, "--no-index\npytest==99.0.0\n")
    expected_sha = "sha256:" + hashlib.sha256(lock.read_bytes()).hexdigest()

    result = kind_python.provision(tmp_path)

    assert field(result, "ok") is False
    assert field(result, "versions") == {}
    assert field(result, "interpreter") is None
    reason = field(result, "reason")
    assert reason.startswith("python environment: [Errno 20] Not a directory: "), reason
    assert field(result, "lockfile_sha256") == expected_sha
    assert (tmp_path / ".hotdocs").is_file()