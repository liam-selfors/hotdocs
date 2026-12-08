# hotdocs-criterion: sha256:fc0f0d7d47b54e652ea6f2916c869e1a7726f5f21283c3a2d68c119a0f810e4b
from pathlib import Path

import pytest

import kind_sql


OK_SQL = (
    "-- views\n"
    "CREATE OR REPLACE VIEW nodes AS\n"
    "SELECT * FROM {src} WHERE path LIKE '{root}/%';\n"
    "-- name: cycles\n"
    "WITH r AS (SELECT 1 AS s, 2 AS t) SELECT s, t FROM r;\n"
)

STR_SQL = (
    "CREATE OR REPLACE VIEW a AS SELECT 1 AS x;\n"
    "-- name: q\n"
    "SELECT 'abc;\n"
)

IDENT_SQL = (
    "-- name: q\n"
    'SELECT "a FROM t;\n'
)

COM_SQL = (
    "/* note\n"
    ";\n"
)

BAD_BYTES = b"SELECT 1; -- \xff\n"


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="")
    return path


CASES = [
    ("ok.sql", OK_SQL, []),
    ("str.sql", STR_SQL, ["parse error: line 3: unclosed string"]),
    ("ident.sql", IDENT_SQL, ["parse error: line 2: unclosed string"]),
    ("com.sql", COM_SQL, ["parse error: line 1: unclosed comment"]),
]


@pytest.mark.parametrize("name,text,expected", CASES, ids=[c[0] for c in CASES])
def test_layout_errors_per_file(tmp_path, name, text, expected):
    path = _write(tmp_path, name, text)
    assert kind_sql.layout_errors(path) == expected


def test_layout_errors_not_utf8(tmp_path):
    path = tmp_path / "bad.sql"
    path.write_bytes(BAD_BYTES)
    assert kind_sql.layout_errors(path) == ["parse error: not UTF-8"]


def test_layout_errors_without_duckdb(tmp_path, monkeypatch):
    ok = _write(tmp_path, "ok.sql", OK_SQL)
    bad_str = _write(tmp_path, "str.sql", STR_SQL)
    empty_dir = tmp_path / "empty_bin"
    empty_dir.mkdir()
    monkeypatch.setenv("PATH", str(empty_dir))

    assert kind_sql.layout_errors(ok) == ["sql needs duckdb >= 2.0.0"]
    assert kind_sql.layout_errors(bad_str) == ["parse error: line 3: unclosed string"]