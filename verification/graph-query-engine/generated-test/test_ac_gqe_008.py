# hotdocs-criterion: sha256:224a46d3ded1e69eb37dad9dcd168eceb299be0c326374007974d04a69aca560
"""AC-GQE-008: decision_lineage gives a set last_ratified_commit, NULL for a
missing one, and has only the columns id and last_ratified_commit."""

from pathlib import Path

import duckdb

import graph_query_engine


COMMIT = "abc1234def5678"


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_fixture(root: Path) -> None:
    _write(
        root,
        "specs/components/foo/component.md",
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
        "one two three\n",
    )
    _write(
        root,
        "specs/components/bar/component.md",
        "---\n"
        "id: comp-bar\n"
        "title: Bar\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "---\n"
        "\n"
        "# Bar\n",
    )
    _write(
        root,
        "specs/components/foo/requirements/R-FOO-001.md",
        "# R-FOO-001\n\nfoo MUST work.\n",
    )
    _write(
        root,
        "specs/components/foo/requirements/R-FOO-002.md",
        "# R-FOO-002\n\nfoo MUST stop.\n",
    )
    _write(
        root,
        "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        root,
        "specs/components/foo/interface/guarantees/G-FOO-001.md",
        "# G-FOO-001\n\nfoo never fails.\n",
    )
    _write(
        root,
        "specs/product/x.md",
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
        "Covers: P-X\n",
    )
    _write(
        root,
        "specs/vars/x.md",
        "---\n"
        "id: VAR-X\n"
        "title: V\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "# V\n",
    )
    # D1: ratified, with last_ratified_commit set.
    _write(
        root,
        "specs/decisions/D1.md",
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: ratified\n"
        "owners: [team]\n"
        "last_ratified_commit: " + COMMIT + "\n"
        "---\n"
        "# D1\n",
    )
    # D2: draft, with no last_ratified_commit field at all.
    _write(
        root,
        "specs/decisions/D2.md",
        "---\n"
        "id: D2\n"
        "title: Two\n"
        "status: draft\n"
        "owners: [team]\n"
        "supersedes: D1\n"
        "builds_on: [D1]\n"
        "---\n"
        "# D2\n",
    )
    for d in ("specs/product", "specs/vars", "specs/decisions"):
        _write(root, d + "/README.md", "# Readme\n\nNotes.\n")


def test_decision_lineage_commit_null_and_columns(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        cur = con.execute("SELECT * FROM decision_lineage")
        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()

        assert columns == ["id", "last_ratified_commit"]

        by_id = {}
        for row in rows:
            assert len(row) == 2
            assert row[0] not in by_id
            by_id[row[0]] = row[1]

        assert set(by_id) == {"D1", "D2"}
        assert by_id["D1"] == COMMIT
        assert by_id["D2"] is None
        assert by_id["D2"] != ""

        null_ids = con.execute(
            "SELECT id FROM decision_lineage WHERE last_ratified_commit IS NULL"
        ).fetchall()
        assert sorted(r[0] for r in null_ids) == ["D2"]
        empty_ids = con.execute(
            "SELECT id FROM decision_lineage WHERE last_ratified_commit = ''"
        ).fetchall()
        assert empty_ids == []
    finally:
        con.close()