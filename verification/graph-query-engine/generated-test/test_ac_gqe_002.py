# hotdocs-criterion: sha256:eeccee6baeec5df3e23f6491c23ffbfacbeee1456cb49b631bf78beddd616b0a
"""AC-GQE-002: edges row count per edge_type on the fixture corpus.

Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
written under a temporary repo_root, when load_views runs and edges is
queried, then the row count per edge_type is depends_on 1, realizes 2,
uses_var 1, depends_on_guarantees 1, covers 3, supersedes 1 and builds_on 1.
"""

from pathlib import Path

import duckdb

import graph_query_engine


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
    "specs/components/foo/requirements/R-FOO-001.md": (
        "# R-FOO-001\n\nfoo MUST work.\n"
    ),
    "specs/components/foo/requirements/R-FOO-002.md": (
        "# R-FOO-002\n\nfoo MUST stop.\n"
    ),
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


def test_ac_gqe_002_edges_row_count_per_edge_type(tmp_path):
    repo_root = tmp_path
    write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT edge_type, count(*) FROM edges GROUP BY edge_type"
        ).fetchall()
    finally:
        con.close()

    counts = {edge_type: int(n) for edge_type, n in rows}
    assert counts == {
        "depends_on": 1,
        "realizes": 2,
        "uses_var": 1,
        "depends_on_guarantees": 1,
        "covers": 3,
        "supersedes": 1,
        "builds_on": 1,
    }