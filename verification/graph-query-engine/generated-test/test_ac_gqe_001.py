# hotdocs-criterion: sha256:50094dac572f689156121eea802c4a385c058816c8146acfcc926e190068da63
"""AC-GQE-001: nodes row count per kind over the fixture corpus."""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _fixture_files():
    return {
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


def _write_corpus(repo_root: Path):
    for rel, content in _fixture_files().items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)


def _connect():
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    return con


def test_nodes_row_count_per_kind_and_no_null_ids(tmp_path):
    repo_root = tmp_path.resolve()
    _write_corpus(repo_root)

    con = _connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        rows = con.execute(
            "SELECT kind, COUNT(*) FROM nodes GROUP BY kind"
        ).fetchall()
        counts = {kind: int(n) for kind, n in rows}

        assert counts == {
            "component": 2,
            "capability": 1,
            "var": 1,
            "decision": 2,
            "guarantee": 1,
            "requirement": 2,
            "acceptance": 1,
            "capability_scenario": 2,
        }

        null_ids = con.execute(
            "SELECT COUNT(*) FROM nodes WHERE id IS NULL"
        ).fetchone()[0]
        assert int(null_ids) == 0

        total = con.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        assert int(total) == 12
    finally:
        con.close()