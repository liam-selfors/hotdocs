# hotdocs-criterion: sha256:556a52d03baec09773ff386c8facf27180a02ced74451429ed8d29fd843fa184
"""AC-GQE-008: decision_lineage gives a set last_ratified_commit verbatim,
NULL (never '') for a decision lacking the field, and only id and
last_ratified_commit as columns."""

from pathlib import Path

import duckdb

import graph_query_engine


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _write_fixture(root: Path) -> None:
    _write(
        root,
        "specs/components/foo/component.md",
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
        + "\n# Foo\n\none two three\n",
    )
    _write(
        root,
        "specs/components/bar/component.md",
        _fm([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [team]",
            "realizes: [P-X]",
        ])
        + "\n# Bar\n",
    )
    _write(root, "specs/components/foo/requirements/R-FOO-001.md",
           "# R-FOO-001\n\nfoo MUST work.\n")
    _write(root, "specs/components/foo/requirements/R-FOO-002.md",
           "# R-FOO-002\n\nfoo MUST stop.\n")
    _write(root, "specs/components/foo/acceptance/AC-FOO-001.md",
           "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n")
    _write(root, "specs/components/foo/interface/guarantees/G-FOO-001.md",
           "# G-FOO-001\n\nfoo never fails.\n")
    _write(
        root,
        "specs/product/x.md",
        _fm(["id: P-X", "title: X", "status: draft", "owners: [team]"])
        + "# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n",
    )
    _write(
        root,
        "specs/vars/x.md",
        _fm(["id: VAR-X", "title: V", "status: draft", "owners: [team]"])
        + "# V\n",
    )
    # D1: ratified, with last_ratified_commit set.
    _write(
        root,
        "specs/decisions/D1.md",
        _fm([
            "id: D1",
            "title: One",
            "status: ratified",
            "owners: [team]",
            "last_ratified_commit: 0000000",
        ])
        + "# D1\n",
    )
    # D2: no last_ratified_commit field at all.
    _write(
        root,
        "specs/decisions/D2.md",
        _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ])
        + "# D2\n",
    )
    for d in ("specs/product", "specs/vars", "specs/decisions"):
        _write(root, d + "/README.md", "# Readme\n\nNotes.\n")


def test_ac_gqe_008_decision_lineage_null_and_columns(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        cur = con.execute("SELECT * FROM decision_lineage")
        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()

        assert sorted(columns) == ["id", "last_ratified_commit"]
        assert len(columns) == 2

        by_id = {}
        id_idx = columns.index("id")
        lrc_idx = columns.index("last_ratified_commit")
        for row in rows:
            by_id[row[id_idx]] = row[lrc_idx]

        assert sorted(by_id) == ["D1", "D2"]
        assert len(rows) == 2

        assert by_id["D1"] == "0000000"
        assert by_id["D2"] is None
        assert by_id["D2"] != ""

        null_count = con.execute(
            "SELECT count(*) FROM decision_lineage "
            "WHERE id = 'D2' AND last_ratified_commit IS NULL"
        ).fetchone()[0]
        assert null_count == 1
        empty_count = con.execute(
            "SELECT count(*) FROM decision_lineage WHERE last_ratified_commit = ''"
        ).fetchone()[0]
        assert empty_count == 0
    finally:
        con.close()