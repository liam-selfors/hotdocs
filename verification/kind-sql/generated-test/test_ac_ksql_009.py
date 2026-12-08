# hotdocs-criterion: sha256:c0e42531d6cc590988a4de91738b047d42856f7cb2854d72d9a42e5d4d9bacdc
import pytest

import kind_sql


B_SQL = (
    "CREATE OR REPLACE VIEW good AS SELECT 1 AS x;\n"
    "CREATE OR REPLACE VIEW later AS SELECT * FROM nope;\n"
    "-- name: q\n"
    "SELECT x FROM good;\n"
)

CATALOG_ERROR = "Catalog Error: Table with name nope does not exist!"


def write_b(tmp_path):
    path = tmp_path / "b.sql"
    path.write_text(B_SQL, encoding="utf-8", newline="")
    return path


def test_view_before_broken_view_runs(tmp_path):
    run = kind_sql.asset_runner(write_b(tmp_path))
    assert run("good", []) == [{"x": 1}]


def test_view_reading_missing_table_raises_catalog_error(tmp_path):
    run = kind_sql.asset_runner(write_b(tmp_path))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("later", [])
    assert str(excinfo.value) == CATALOG_ERROR


def test_named_query_runs_every_view_and_raises(tmp_path):
    run = kind_sql.asset_runner(write_b(tmp_path))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("q", [])
    assert str(excinfo.value) == CATALOG_ERROR


def test_no_duckdb_on_path_raises(tmp_path, monkeypatch):
    run = kind_sql.asset_runner(write_b(tmp_path))
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    monkeypatch.setenv("PATH", str(empty_dir))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("good", [])
    assert str(excinfo.value) == "sql needs duckdb >= 2.0.0"