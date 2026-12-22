# hotdocs-criterion: sha256:25cb3f3f84af8df352b86a5e450f02bc346e8ab3b1c85b071fcb1384274e3705
"""AC-GQE-010 (R-GQE-002): the decision arms of `edges` read only a
decision's frontmatter block, never its prose, and a flow-style
`builds_on` list yields one row per entry."""

from pathlib import Path

import duckdb

import graph_query_engine


def _write(repo_root: Path, rel: str, text: str) -> None:
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_fixture(repo_root: Path) -> None:
    files = {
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
            "last_ratified_commit: 0000000\n"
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
    for rel, text in files.items():
        _write(repo_root, rel, text)


def _edges(repo_root: Path):
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        return [
            tuple(row)
            for row in con.execute(
                "SELECT source_id, target_id, edge_type FROM edges"
            ).fetchall()
        ]
    finally:
        con.close()


def test_decision_prose_quoting_fields_yields_no_decision_edges(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)
    _write(
        repo_root,
        "specs/decisions/D3.md",
        "---\n"
        "id: D3\n"
        "title: Three\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# D3\n"
        "\n"
        "This decision quotes `supersedes: D1` and `builds_on: [D2]` in prose.\n"
        "\n"
        "supersedes: D1\n"
        "builds_on: [D2]\n",
    )

    rows = _edges(repo_root)

    d3_decision_rows = [
        r for r in rows
        if r[0] == "D3" and r[2] in ("supersedes", "builds_on")
    ]
    assert d3_decision_rows == []

    # The decision arms still work for a decision that does declare them.
    assert ("D2", "D1", "supersedes") in rows
    assert ("D2", "D1", "builds_on") in rows


def test_builds_on_list_yields_one_row_per_entry(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)
    _write(
        repo_root,
        "specs/decisions/D4.md",
        "---\n"
        "id: D4\n"
        "title: Four\n"
        "status: draft\n"
        "owners: [team]\n"
        "builds_on: [D1, D2]\n"
        "---\n"
        "\n"
        "# D4\n",
    )

    rows = _edges(repo_root)

    d4_rows = sorted(r for r in rows if r[0] == "D4")
    assert d4_rows == [
        ("D4", "D1", "builds_on"),
        ("D4", "D2", "builds_on"),
    ]