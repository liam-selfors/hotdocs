# hotdocs-criterion: sha256:021d3e77bf2f0f3ed5efb2e2abf564488e6572b7a2de47bd8bb7d745e6841f5e
"""AC-GQE-010: the decision arms of `edges` read only frontmatter.

A decision whose prose quotes `supersedes:`/`builds_on:` but whose
frontmatter declares neither contributes no supersedes/builds_on edge;
a decision declaring `builds_on: [D1, D2]` contributes exactly two
builds_on rows.
"""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _write(repo_root, rel, text):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_fixture(repo_root):
    files = {
        "specs/components/foo/component.md": _fm([
            "id: comp-foo",
            "title: Foo",
            "status: draft",
            "owners: [team]",
            "depends_on: [comp-bar]",
            "realizes: [P-X]",
            "uses_var: [VAR-X]",
            "depends_on_guarantees: [G-BAR-001]",
        ]) + "\n# Foo\n\none two three\n",
        "specs/components/bar/component.md": _fm([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [team]",
            "realizes: [P-X]",
        ]) + "\n# Bar\n",
        "specs/components/foo/requirements/R-FOO-001.md":
            "# R-FOO-001\n\nfoo MUST work.\n",
        "specs/components/foo/requirements/R-FOO-002.md":
            "# R-FOO-002\n\nfoo MUST stop.\n",
        "specs/components/foo/acceptance/AC-FOO-001.md":
            "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
        "specs/components/foo/interface/guarantees/G-FOO-001.md":
            "# G-FOO-001\n\nfoo never fails.\n",
        "specs/product/x.md": _fm([
            "id: P-X",
            "title: X",
            "status: draft",
            "owners: [team]",
        ]) + "# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n",
        "specs/vars/x.md": _fm([
            "id: VAR-X",
            "title: V",
            "status: draft",
            "owners: [team]",
        ]) + "# V\n",
        "specs/decisions/D1.md": _fm([
            "id: D1",
            "title: One",
            "status: ratified",
            "owners: [team]",
            "last_ratified_commit: 0000000",
        ]) + "# D1\n",
        "specs/decisions/D2.md": _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ]) + "# D2\n",
        "specs/product/README.md": "# Readme\n\nNotes.\n",
        "specs/vars/README.md": "# Readme\n\nNotes.\n",
        "specs/decisions/README.md": "# Readme\n\nNotes.\n",
    }
    for rel, text in files.items():
        _write(repo_root, rel, text)


def _write_criterion_decisions(repo_root):
    # D3: prose quotes both fields, including at a line start, but the
    # frontmatter declares neither.
    _write(
        repo_root,
        "specs/decisions/D3.md",
        _fm([
            "id: D3",
            "title: Three",
            "status: draft",
            "owners: [team]",
        ])
        + "# D3\n\n"
        + "An earlier draft wrote `supersedes: D1` and `builds_on: [D2]`\n"
        + "in its frontmatter; this one does not. Quoted at a line start:\n"
        + "\n"
        + "supersedes: D1\n"
        + "builds_on: [D2]\n",
    )
    # D4: frontmatter declares builds_on: [D1, D2].
    _write(
        repo_root,
        "specs/decisions/D4.md",
        _fm([
            "id: D4",
            "title: Four",
            "status: draft",
            "owners: [team]",
            "builds_on: [D1, D2]",
        ])
        + "# D4\n",
    )


def _load(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)
    _write_criterion_decisions(repo_root)
    con = duckdb.connect()
    graph_query_engine.load_views(con, repo_root)
    return con


def test_prose_quoted_fields_make_no_decision_edges(tmp_path):
    con = _load(tmp_path)

    # Sanity: the decision arms do produce edges from real frontmatter,
    # so the absence asserted below is not vacuous.
    d2_rows = sorted(
        con.execute(
            "SELECT source_id, target_id, edge_type FROM edges "
            "WHERE source_id = 'D2' "
            "AND edge_type IN ('supersedes', 'builds_on')"
        ).fetchall()
    )
    assert d2_rows == [("D2", "D1", "builds_on"), ("D2", "D1", "supersedes")]

    d3_rows = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges "
        "WHERE source_id = 'D3' "
        "AND edge_type IN ('supersedes', 'builds_on')"
    ).fetchall()
    assert d3_rows == []

    # No decision-arm row may carry a null or empty source either (a
    # prose match without the frontmatter id would surface that way).
    stray = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges "
        "WHERE edge_type IN ('supersedes', 'builds_on') "
        "AND (source_id IS NULL OR source_id = '')"
    ).fetchall()
    assert stray == []


def test_builds_on_list_gives_exactly_one_row_per_entry(tmp_path):
    con = _load(tmp_path)

    rows = sorted(
        con.execute(
            "SELECT source_id, target_id, edge_type FROM edges "
            "WHERE source_id = 'D4' AND edge_type = 'builds_on'"
        ).fetchall()
    )
    assert rows == [("D4", "D1", "builds_on"), ("D4", "D2", "builds_on")]

    d4_supersedes = con.execute(
        "SELECT source_id, target_id, edge_type FROM edges "
        "WHERE source_id = 'D4' AND edge_type = 'supersedes'"
    ).fetchall()
    assert d4_supersedes == []