# hotdocs-criterion: sha256:5480ead79c8d54c76f51e45090a45d8375d1be2d3e6fefb51bc5079ef5b9d062
"""AC-GQE-014: load_views on an empty repo_root creates all eight views, each empty.

Covers: R-GQE-007
"""

import duckdb
import pytest

import graph_query_engine


VIEWS = [
    "nodes",
    "edges",
    "component_docs",
    "component_context",
    "component_provenance",
    "component_size",
    "bundle_size",
    "decision_lineage",
]


@pytest.fixture
def empty_repo_root(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    assert not (repo_root / "specs").exists()
    assert not (repo_root / "verification").exists()
    assert list(repo_root.iterdir()) == []
    return repo_root


def test_load_views_on_empty_corpus_raises_nothing(empty_repo_root):
    # A plain connection: no extension installed or loaded (D414).
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, empty_repo_root)
    finally:
        con.close()


def test_every_view_exists_on_empty_corpus(empty_repo_root):
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, empty_repo_root)
        names = {
            row[0]
            for row in con.execute(
                "SELECT view_name FROM duckdb_views() WHERE NOT internal"
            ).fetchall()
        }
        for view in VIEWS:
            assert view in names, "view " + repr(view) + " was not created"
    finally:
        con.close()


@pytest.mark.parametrize("view", VIEWS)
def test_each_view_returns_zero_rows_on_empty_corpus(empty_repo_root, view):
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, empty_repo_root)
        rows = con.execute('SELECT * FROM "' + view + '"').fetchall()
        assert rows == []
        count = con.execute('SELECT count(*) FROM "' + view + '"').fetchone()[0]
        assert count == 0
    finally:
        con.close()