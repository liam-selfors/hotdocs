# hotdocs-criterion: sha256:ee9fa21c186b97753e0dbd2b81891858c4c3c2de4c6d8e8c5a7e1ada37f596ba
"""AC-GQE-006: component_size over the fixture corpus gives foo 26 and bar 2."""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _write_fixture(repo_root: Path) -> None:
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
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def test_ac_gqe_006_component_size_word_counts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    con = duckdb.connect()
    try:
        con.execute("INSTALL yaml FROM community")
        con.execute("LOAD yaml")
        graph_query_engine.load_views(con, repo_root)

        rows = con.execute(
            "SELECT component_id, word_count FROM component_size"
        ).fetchall()
    finally:
        con.close()

    sizes = {component_id: word_count for component_id, word_count in rows}
    assert len(rows) == len(sizes), rows
    assert sizes == {"foo": 26, "bar": 2}
    assert sizes["foo"] == 26
    assert sizes["bar"] == 2