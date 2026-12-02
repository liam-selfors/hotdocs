# hotdocs-criterion: sha256:42cf3c26252020376ee8aad6a2b714d22a34d4be1a7df9b388ae38cf4a93966f
import os
import re
import shutil

import kind_sql


EXPECTED_KEYS = {"ok", "reason", "versions", "lockfile_sha256", "interpreter"}


def write_logging_fake(bin_dir, version_line):
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = str((bin_dir / "log.txt").resolve())
    text = (
        "#!/bin/sh\n"
        + 'if [ "$1" = "--version" ]; then echo "' + version_line + '"; exit 0; fi\n'
        + "printf '%s\\n' \"ARGS $*\" >> \"" + log + "\"\n"
        + "while IFS= read -r l; do printf '%s\\n' \"$l\" >> \"" + log + "\"; "
        + "case \"$l\" in *nosuch*) bad=1;; esac; done\n"
        + 'if [ -n "$bad" ]; then echo "IO Error: Failed to download extension nosuch" >&2; exit 1; fi\n'
        + "echo '[{\"a\": 1}]'\n"
    )
    fake = bin_dir / "duckdb"
    fake.write_text(text, encoding="utf-8", newline="")
    os.chmod(fake, 0o755)
    return fake


def write_failing_fake(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake = bin_dir / "duckdb"
    fake.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8", newline="")
    os.chmod(fake, 0o755)
    return fake


def test_real_duckdb_ok_and_writes_nothing(tmp_path):
    assert shutil.which("duckdb") is not None, "duckdb must be on PATH"
    result = kind_sql.provision(tmp_path)
    assert isinstance(result, dict)
    assert set(result.keys()) == EXPECTED_KEYS
    assert result["ok"] is True
    assert result["reason"] == ""
    assert result["lockfile_sha256"] is None
    assert result["interpreter"] is None
    versions = result["versions"]
    assert isinstance(versions, dict)
    assert list(versions.keys()) == ["duckdb"]
    version = versions["duckdb"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert int(version.split(".")[0]) >= 2
    assert list(tmp_path.iterdir()) == []


def test_no_duckdb_on_path(tmp_path, monkeypatch):
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("PATH", str(empty_dir))
    result = kind_sql.provision(repo)
    assert result == {
        "ok": False,
        "reason": "sql needs duckdb >= 2.0.0",
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }


def test_old_duckdb_version(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    write_logging_fake(bin_dir, "v1.4.2 (Andium) 1d7a3b5e")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    result = kind_sql.provision(repo)
    assert result == {
        "ok": False,
        "reason": "sql needs duckdb >= 2.0.0",
        "versions": {},
        "lockfile_sha256": None,
        "interpreter": None,
    }


def test_unparseable_version(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    write_logging_fake(bin_dir, "hello")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    result = kind_sql.provision(repo)
    assert set(result.keys()) == EXPECTED_KEYS
    assert result["ok"] is False
    assert result["reason"] == "sql environment: duckdb --version printed hello"
    assert result["versions"] == {}


def test_failing_duckdb(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    write_failing_fake(bin_dir)
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    result = kind_sql.provision(repo)
    assert set(result.keys()) == EXPECTED_KEYS
    assert result["ok"] is False
    assert result["reason"] == "sql environment: duckdb --version failed"
    assert result["versions"] == {}


def test_default_version_line(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    write_logging_fake(bin_dir, "v2.0.1 (Cyanoptera) 8d78114e90")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("PATH", str(bin_dir))
    result = kind_sql.provision(repo)
    assert result == {
        "ok": True,
        "reason": "",
        "versions": {"duckdb": "2.0.1"},
        "lockfile_sha256": None,
        "interpreter": None,
    }
    assert list(repo.iterdir()) == []