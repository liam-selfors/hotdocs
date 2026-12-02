# hotdocs-criterion: sha256:c49dd2c6ada52e63bd0a03218ef155a6efac3a6fb8eb3187afb4c2dd36f87250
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
def con():
    connection = duckdb.connect()
    connection.execute("INSTALL yaml FROM community")
    connection.execute("LOAD yaml")
    yield connection
    connection.close()


def test_empty_repo_root_load_views_creates_every_view_with_zero_rows(tmp_path, con):
    repo_root = tmp_path.resolve()
    assert list(repo_root.iterdir()) == []
    assert not (repo_root / "specs").exists()
    assert not (repo_root / "verification").exists()

    # Must raise nothing.
    graph_query_engine.load_views(con, repo_root)

    existing = {
        row[0]
        for row in con.execute(
            "SELECT view_name FROM duckdb_views() WHERE NOT internal"
        ).fetchall()
    }
    for view in VIEWS:
        assert view in existing, "view " + repr(view) + " was not created"

    for view in VIEWS:
        count = con.execute('SELECT count(*) FROM "' + view + '"').fetchone()[0]
        assert count == 0, "view " + repr(view) + " returned " + repr(count) + " rows"
        rows = con.execute('SELECT * FROM "' + view + '"').fetchall()
        assert rows == [], "view " + repr(view) + " returned rows " + repr(rows)