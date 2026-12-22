# hotdocs-criterion: sha256:2667fa09410d3f4b2f6636c5099fe8e871e490749fb3b47e057e3330b1c00fd2
import duckdb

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


def test_ac_gqe_014_empty_repo_root_creates_all_views_with_no_rows(tmp_path):
    repo_root = tmp_path.resolve()
    assert not (repo_root / "specs").exists()
    assert not (repo_root / "verification").exists()
    assert list(repo_root.iterdir()) == []

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        for view in VIEWS:
            rows = con.execute('SELECT * FROM "' + view + '"').fetchall()
            assert rows == [], (view, rows)
            count = con.execute('SELECT count(*) FROM "' + view + '"').fetchone()[0]
            assert count == 0, (view, count)
    finally:
        con.close()