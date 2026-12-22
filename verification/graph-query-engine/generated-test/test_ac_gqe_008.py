# hotdocs-criterion: sha256:7b4c6fd1852494c4a41ea48579942d9d5036845b827b5f218e66fd84b1669b68
"""AC-GQE-008: decision_lineage returns id and last_ratified_commit only,
with NULL (never an empty string) for a decision that has no
last_ratified_commit field."""

from pathlib import Path

import duckdb

import graph_query_engine


def _write(repo_root: Path, rel: str, text: str) -> None:
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_corpus(repo_root: Path) -> None:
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
        # The ratified decision carries a last_ratified_commit.
        "specs/decisions/D1.md": (
            "---\n"
            "id: D1\n"
            "title: One\n"
            "status: ratified\n"
            "owners: [team]\n"
            "last_ratified_commit: ratified-here\n"
            "---\n"
            "# D1\n"
        ),
        # This decision has no last_ratified_commit field at all.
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
    for rel, text in files.items():
        _write(repo_root, rel, text)


def test_ac_gqe_008_decision_lineage_commit_and_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_corpus(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        cur = con.execute("SELECT * FROM decision_lineage")
        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()
    finally:
        con.close()

    # The view has no other columns than id and last_ratified_commit.
    assert sorted(columns) == ["id", "last_ratified_commit"]
    assert len(columns) == 2

    by_id = {}
    for row in rows:
        record = dict(zip(columns, row))
        by_id[record["id"]] = record["last_ratified_commit"]

    assert sorted(by_id) == ["D1", "D2"]
    assert len(rows) == 2

    # The first decision's last_ratified_commit is that commit.
    assert by_id["D1"] == "ratified-here"

    # The second decision's is NULL, not an empty string.
    assert by_id["D2"] is None
    assert by_id["D2"] != ""