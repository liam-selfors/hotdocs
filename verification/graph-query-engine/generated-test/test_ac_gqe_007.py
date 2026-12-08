# hotdocs-criterion: sha256:599e12d06fa7eeb248ea0fe92ebbec9e3125c2b806f478ed3ff0b869a4a4a8c8
"""AC-GQE-007: load_views is idempotent on the same connection.

Given a DuckDB connection with load_views already called once,
when load_views is called again on the same connection,
then it succeeds without error and every view still returns the same
results as the first call.
"""

from pathlib import Path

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


FIXTURE = {
    "specs/components/foo/component.md": (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: [comp-bar]\n"
        "realizes: [P-X]\n"
        "uses_var: [VAR-X]\n"
        "depends_on_guarantees: [G-BAR-001]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "one two three\n"
    ),
    "specs/components/bar/component.md": (
        "---\n"
        "id: comp-bar\n"
        "title: Bar\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "---\n"
        "\n"
        "# Bar\n"
    ),
    "specs/components/foo/requirements/R-FOO-001.md": "# R-FOO-001\n\nfoo MUST work.\n",
    "specs/components/foo/requirements/R-FOO-002.md": "# R-FOO-002\n\nfoo MUST stop.\n",
    "specs/components/foo/acceptance/AC-FOO-001.md": (
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    ),
    "specs/components/foo/interface/guarantees/G-FOO-001.md": (
        "# G-FOO-001\n\nfoo never fails.\n"
    ),
    "specs/product/x.md": (
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "Covers: P-X\n"
        "\n"
        "### CS-X-002\n"
        "Covers: P-X\n"
    ),
    "specs/vars/x.md": (
        "---\n"
        "id: VAR-X\n"
        "title: V\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# V\n"
    ),
    "specs/decisions/D1.md": (
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: ratified\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# D1\n"
    ),
    "specs/decisions/D2.md": (
        "---\n"
        "id: D2\n"
        "title: Two\n"
        "status: draft\n"
        "owners: [team]\n"
        "supersedes: D1\n"
        "builds_on: [D1]\n"
        "---\n"
        "\n"
        "# D2\n"
    ),
    "specs/product/README.md": "# Readme\n\nNotes.\n",
    "specs/vars/README.md": "# Readme\n\nNotes.\n",
    "specs/decisions/README.md": "# Readme\n\nNotes.\n",
}


def write_fixture(repo_root: Path) -> None:
    for rel, text in FIXTURE.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    return con


def snapshot(con):
    """Return {view: (column names, sorted row reprs)} for every view."""
    result = {}
    for view in VIEWS:
        cur = con.execute('SELECT * FROM "' + view.replace('"', '""') + '"')
        rows = cur.fetchall()
        columns = [d[0] for d in cur.description]
        result[view] = (columns, sorted(repr(tuple(r)) for r in rows))
    return result


def test_load_views_twice_succeeds_and_views_unchanged(tmp_path):
    repo_root = tmp_path.resolve()
    write_fixture(repo_root)
    con = connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        first = snapshot(con)

        # Guard against a vacuous comparison: the fixture yields real rows.
        assert len(first["nodes"][1]) > 0
        assert len(first["edges"][1]) > 0

        # Second call on the same connection must not raise.
        graph_query_engine.load_views(con, repo_root)
        second = snapshot(con)

        for view in VIEWS:
            assert second[view][0] == first[view][0], (
                "columns of view " + repr(view) + " changed after second load_views"
            )
            assert second[view][1] == first[view][1], (
                "rows of view " + repr(view) + " changed after second load_views"
            )
    finally:
        con.close()