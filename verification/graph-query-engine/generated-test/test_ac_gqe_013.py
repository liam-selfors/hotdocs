# hotdocs-criterion: sha256:8e2cc047434ce82ff7d07665314a80bf4d3c7243bcd264756d7bbd4b51a23c2a
"""AC-GQE-013: the `edges` view over the fixture corpus has exactly ten rows.

Covers: R-GQE-002

The fixture corpus is the one in
specs/architecture/graph-query-engine-fixture.md, written under a temporary
repo_root. No DuckDB extension is installed or loaded (D414): a plain
duckdb.connect() is passed to load_views.
"""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


FIXTURE = {
    "specs/components/foo/component.md": (
        _fm([
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [team]",
            "depends_on: [comp-bar]",
            "realizes: [P-X]",
            "uses_var: [VAR-X]",
            "depends_on_guarantees: [G-BAR-001]",
        ])
        + "\n# Foo\n\none two three\n"
    ),
    "specs/components/bar/component.md": (
        _fm([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [team]",
            "realizes: [P-X]",
        ])
        + "\n# Bar\n"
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
        _fm([
            "id: P-X",
            "title: X",
            "status: draft",
            "owners: [team]",
        ])
        + "\n# X\n\n"
        + "### CS-X-001\nCovers: P-X\n\n"
        + "### CS-X-002\nCovers: P-X\n"
    ),
    "specs/vars/x.md": (
        _fm([
            "id: VAR-X",
            "title: V",
            "status: draft",
            "owners: [team]",
        ])
        + "\n# V\n"
    ),
    "specs/decisions/D1.md": (
        _fm([
            "id: D1",
            "title: One",
            "status: ratified",
            "owners: [team]",
            "last_ratified_commit: 0000000",
        ])
        + "\n# D1\n"
    ),
    "specs/decisions/D2.md": (
        _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ])
        + "\n# D2\n"
    ),
    "specs/product/README.md": "# Readme\n\nNotes.\n",
    "specs/vars/README.md": "# Readme\n\nNotes.\n",
    "specs/decisions/README.md": "# Readme\n\nNotes.\n",
}


def _write_fixture(repo_root: Path) -> None:
    for rel, text in FIXTURE.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


EXPECTED = {
    ("comp-foo", "comp-bar", "depends_on"),
    ("comp-foo", "P-X", "realizes"),
    ("comp-bar", "P-X", "realizes"),
    ("comp-foo", "VAR-X", "uses_var"),
    ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
    ("AC-FOO-001", "R-FOO-001", "covers"),
    ("CS-X-001", "P-X", "covers"),
    ("CS-X-002", "P-X", "covers"),
    ("D2", "D1", "supersedes"),
    ("D2", "D1", "builds_on"),
}


def test_ac_gqe_013_edges_has_exactly_the_ten_fixture_rows(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT source_id, target_id, edge_type FROM edges"
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 10, rows
    assert set(tuple(r) for r in rows) == EXPECTED