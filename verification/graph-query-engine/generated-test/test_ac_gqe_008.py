# hotdocs-criterion: sha256:3afc4a4e773b4c684f9eda49f691b7c62f6a2da40d21196bb6c3e972c42ae6c0
import duckdb

import graph_query_engine


COMMIT = "0000000"


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_fixture(repo_root):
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
        # D1: ratified, with last_ratified_commit set.
        "specs/decisions/D1.md": (
            "---\n"
            "id: D1\n"
            "title: One\n"
            "status: ratified\n"
            "owners: [team]\n"
            "last_ratified_commit: " + COMMIT + "\n"
            "---\n"
            "# D1\n"
        ),
        # D2: no last_ratified_commit field at all.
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


def _connect_and_load(repo_root):
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    graph_query_engine.load_views(con, repo_root)
    return con


def test_decision_lineage_last_ratified_commit_set_or_null(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)
    con = _connect_and_load(repo_root)

    cur = con.execute("SELECT * FROM decision_lineage")
    rows = cur.fetchall()
    columns = [d[0] for d in cur.description]

    # The view has no other columns than id and last_ratified_commit.
    assert sorted(columns) == ["id", "last_ratified_commit"]
    assert len(columns) == 2

    id_idx = columns.index("id")
    lrc_idx = columns.index("last_ratified_commit")
    by_id = {row[id_idx]: row[lrc_idx] for row in rows}

    # One row per decision record (README has no frontmatter, so no row).
    assert len(rows) == 2
    assert set(by_id) == {"D1", "D2"}

    # The ratified decision's last_ratified_commit is that commit.
    assert by_id["D1"] == COMMIT

    # The decision with no field at all is NULL, not an empty string.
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


def test_decision_lineage_describe_has_only_two_columns(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)
    con = _connect_and_load(repo_root)

    described = con.execute("DESCRIBE decision_lineage").fetchall()
    names = [row[0] for row in described]
    assert sorted(names) == ["id", "last_ratified_commit"]