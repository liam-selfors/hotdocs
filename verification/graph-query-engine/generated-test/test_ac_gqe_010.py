# hotdocs-criterion: sha256:4e2242d13e92e1dbf421e813899573e8ffb048c6de575ccb25189eb280fc3850
"""AC-GQE-010: the decision arms of `edges` read only the frontmatter block.

Given a decision whose prose quotes `supersedes: D1` and `builds_on: [D2]`
but whose frontmatter declares neither, `edges` has no supersedes or
builds_on row for it. Given a decision whose frontmatter declares
`builds_on: [D1, D2]`, `edges` has exactly the two builds_on rows for it.
"""

from pathlib import Path

import duckdb
import pytest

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
    "specs/components/foo/requirements/R-FOO-001.md": "# R-FOO-001\n\nfoo MUST work.\n",
    "specs/components/foo/requirements/R-FOO-002.md": "# R-FOO-002\n\nfoo MUST stop.\n",
    "specs/components/foo/acceptance/AC-FOO-001.md": (
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    ),
    "specs/components/foo/interface/guarantees/G-FOO-001.md": "# G-FOO-001\n\nfoo never fails.\n",
    "specs/product/x.md": (
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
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
        "# V\n"
    ),
    "specs/decisions/D1.md": (
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: ratified\n"
        "owners: [team]\n"
        "---\n"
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
        "# D2\n"
    ),
    "specs/product/README.md": "# Readme\n\nNotes.\n",
    "specs/vars/README.md": "# Readme\n\nNotes.\n",
    "specs/decisions/README.md": "# Readme\n\nNotes.\n",
}

# A decision whose prose quotes both fields (inline and at a line start)
# but whose frontmatter declares neither.
PROSE_ONLY_DECISION = (
    "---\n"
    "id: D3\n"
    "title: Three\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "# D3\n"
    "\n"
    "This decision quotes `supersedes: D1` and `builds_on: [D2]` in prose.\n"
    "\n"
    "supersedes: D1\n"
    "builds_on: [D2]\n"
)

# A decision whose frontmatter declares builds_on: [D1, D2].
BUILDS_ON_DECISION = (
    "---\n"
    "id: D4\n"
    "title: Four\n"
    "status: draft\n"
    "owners: [team]\n"
    "builds_on: [D1, D2]\n"
    "---\n"
    "# D4\n"
)


def _write(repo_root, files):
    for rel, text in files.items():
        path = Path(repo_root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


@pytest.fixture
def con(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(repo_root, FIXTURE)
    _write(
        repo_root,
        {
            "specs/decisions/D3.md": PROSE_ONLY_DECISION,
            "specs/decisions/D4.md": BUILDS_ON_DECISION,
        },
    )
    connection = duckdb.connect()
    connection.execute("INSTALL yaml FROM community")
    connection.execute("LOAD yaml")
    graph_query_engine.load_views(connection, repo_root)
    yield connection
    connection.close()


def test_prose_quoted_fields_produce_no_decision_edges(con):
    rows = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges "
        "WHERE source_id = 'D3' AND edge_type IN ('supersedes', 'builds_on')"
    ).fetchall()
    assert rows == []


def test_frontmatter_builds_on_list_yields_exactly_its_rows(con):
    rows = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges WHERE source_id = 'D4'"
    ).fetchall()
    assert sorted(rows) == [
        ("D4", "D1", "builds_on"),
        ("D4", "D2", "builds_on"),
    ]


def test_decision_arms_still_read_frontmatter_fields(con):
    # Sanity: the decision arms do work for a frontmatter-declared decision,
    # so the empty result for D3 is not merely a broken arm.
    rows = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges "
        "WHERE source_id = 'D2' AND edge_type IN ('supersedes', 'builds_on')"
    ).fetchall()
    assert sorted(rows) == [
        ("D2", "D1", "builds_on"),
        ("D2", "D1", "supersedes"),
    ]