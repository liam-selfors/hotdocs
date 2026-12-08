# hotdocs-criterion: sha256:88117fbd2348ec1ac59f3ee378faf06f80844c563e5fc0de568ab5b9ae6769c9
import os
import re
from pathlib import Path

import pytest

import kind_sql


VERSION_LINE = "v2.0.1 (Cyanoptera) 8d78114e90"

SQL_TEXT = (
    "-- views\n"
    "CREATE OR REPLACE VIEW v AS SELECT '{p}' AS a;\n"
    "CREATE OR REPLACE VIEW w AS SELECT * FROM v;\n"
)

EXTENSIONS_TEXT = "spatial\nh3 FROM community\n"


def _write_logging_fake(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = (bin_dir / "log.txt").resolve()
    lines = [
        "#!/bin/sh",
        'if [ "$1" = "--version" ]; then echo "' + VERSION_LINE + '"; exit 0; fi',
        "printf '%s\\n' \"ARGS $*\" >> \"" + str(log) + "\"",
        "while IFS= read -r l; do printf '%s\\n' \"$l\" >> \"" + str(log)
        + "\"; case \"$l\" in *nosuch*) bad=1;; esac; done",
        'if [ -n "$bad" ]; then echo "IO Error: Failed to download extension nosuch" >&2; exit 1; fi',
        "echo '[{\"a\": 1}]'",
    ]
    script = "\n".join(lines) + "\n"
    fake = bin_dir / "duckdb"
    fake.write_text(script, encoding="utf-8", newline="")
    os.chmod(fake, 0o755)
    return log


def _write_hanging_fake(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake = bin_dir / "duckdb"
    fake.write_text("#!/bin/sh\nwhile :; do :; done\n", encoding="utf-8", newline="")
    os.chmod(fake, 0o755)


def _make_project(tmp_path):
    root = (tmp_path / "proj").resolve()
    ext = root / "environments" / "sql" / "extensions.txt"
    ext.parent.mkdir(parents=True, exist_ok=True)
    ext.write_text(EXTENSIONS_TEXT, encoding="utf-8", newline="")
    q = root / "gen" / "demo" / "sql" / "q.sql"
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_text(SQL_TEXT, encoding="utf-8", newline="")
    return root, q


def test_ac_ksql_010_run_script_and_result(tmp_path, monkeypatch):
    root, q = _make_project(tmp_path)
    bin_dir = (tmp_path / "bin").resolve()
    log = _write_logging_fake(bin_dir)
    monkeypatch.setenv("PATH", str(bin_dir))

    run = kind_sql.asset_runner(q)
    result = run("v", [{"p": "it"}, {"e": [{"k": "x"}]}])

    assert result == [{"a": 1}]

    ext_dir = str(root / ".hotdocs" / "env" / "sql" / "extensions")
    log_lines = log.read_text(encoding="utf-8").split("\n")
    if log_lines and log_lines[-1] == "":
        log_lines = log_lines[:-1]

    expected_before = [
        "ARGS -json :memory:",
        "SET extension_directories=['" + ext_dir + "'];",
        "SET autoinstall_known_extensions=false;",
        "SET autoload_known_extensions=false;",
        "LOAD spatial;",
        "LOAD h3;",
        'CREATE TABLE "e" ("k" VARCHAR);',
    ]
    expected_after = [
        "-- views",
        "CREATE OR REPLACE VIEW v AS SELECT 'it' AS a;",
        'SELECT * FROM "v";',
    ]

    assert len(log_lines) == len(expected_before) + 1 + len(expected_after), log_lines
    assert log_lines[: len(expected_before)] == expected_before
    insert_line = log_lines[len(expected_before)]
    pattern = (
        r"INSERT INTO \"e\" SELECT \* FROM read_json\('/.+/t0\.json', "
        r"format='array', columns=\{'k': 'VARCHAR'\}\);"
    )
    assert re.fullmatch(pattern, insert_line), insert_line
    assert log_lines[len(expected_before) + 1:] == expected_after


def test_ac_ksql_010_timeout(tmp_path, monkeypatch):
    root, q = _make_project(tmp_path)
    bin_dir = (tmp_path / "hangbin").resolve()
    _write_hanging_fake(bin_dir)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setattr(kind_sql, "TIMEOUT_SECONDS", 1)

    run = kind_sql.asset_runner(q)
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("v", [{"p": "it"}, {"e": [{"k": "x"}]}])
    assert str(excinfo.value) == "timed out after 1 seconds"