# hotdocs-criterion: sha256:e87d70bfce592d6c92d33b9447a212a3c0bbf67e1beae1287d21078f5468551f
import hashlib
import os
from pathlib import Path

import kind_sql


VERSION_LINE = "v2.0.1 (Cyanoptera) 8d78114e90"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_logging_fake(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "log.txt"
    log_s = str(log)
    script = (
        "#!/bin/sh\n"
        + 'if [ "$1" = "--version" ]; then echo "' + VERSION_LINE + '"; exit 0; fi\n'
        + "printf '%s\\n' \"ARGS $*\" >> \"" + log_s + "\"\n"
        + "while IFS= read -r l; do printf '%s\\n' \"$l\" >> \"" + log_s + "\"; "
        + "case \"$l\" in *nosuch*) bad=1;; esac; done\n"
        + 'if [ -n "$bad" ]; then echo "IO Error: Failed to download extension nosuch" >&2; exit 1; fi\n'
        + "echo '[{\"a\": 1}]'\n"
    )
    fake = bin_dir / "duckdb"
    fake.write_text(script, encoding="utf-8", newline="")
    os.chmod(fake, 0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    return log


def sha(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def read_log_lines(log):
    if not log.exists():
        return []
    return log.read_text(encoding="utf-8").splitlines()


def test_ac_ksql_006(tmp_path, monkeypatch):
    log = make_logging_fake(tmp_path, monkeypatch)

    repo_root = tmp_path / "proj"
    lock_dir = repo_root / "environments" / "sql"
    lock_dir.mkdir(parents=True)
    lockfile = lock_dir / "extensions.txt"
    lockfile.write_bytes(b"spatial\n\nh3 FROM community\n")

    result = kind_sql.provision(repo_root)

    assert dict(result) == {
        "ok": True,
        "reason": "",
        "versions": {"duckdb": "2.0.1"},
        "lockfile_sha256": sha(lockfile),
        "interpreter": None,
    }
    assert (repo_root / ".hotdocs/env/sql/extensions").is_dir()

    ext = str(repo_root.resolve() / ".hotdocs/env/sql/extensions")
    ext_sql = "'" + ext.replace("'", "''") + "'"
    set_line = "SET extension_directories=[" + ext_sql + "];"
    assert read_log_lines(log) == [
        "ARGS :memory:",
        set_line,
        "INSTALL spatial;",
        "ARGS :memory:",
        set_line,
        "INSTALL h3 FROM community;",
    ]

    # A failing install stops provision; later lines never run.
    lockfile.write_bytes(b"spatial\nnosuch FROM community\njson\n")
    log.unlink()

    result2 = kind_sql.provision(repo_root)
    assert field(result2, "ok") is False
    assert field(result2, "versions") == {}
    assert field(result2, "lockfile_sha256") == sha(lockfile)
    assert field(result2, "reason") == (
        "sql environment: install nosuch FROM community failed: "
        "IO Error: Failed to download extension nosuch"
    )
    assert "INSTALL json;" not in read_log_lines(log)

    # A line that is not an extension fails before any install.
    lockfile.write_bytes(b"Spatial!\n")
    result3 = kind_sql.provision(repo_root)
    assert field(result3, "reason") == (
        "sql environment: install Spatial! failed: not an extension"
    )