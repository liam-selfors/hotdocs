# hotdocs-criterion: sha256:eeeb9b31b95cafb6c9d069c14309fefb6a73428b817733243a117381fe6275da
"""AC-GQE-009: a scalar `supersedes: D2` line yields exactly one supersedes edge,
and both decisions (one deprecated) appear as `decision` nodes."""

from pathlib import Path

import duckdb

import graph_query_engine


FM = "---\nid: {}\ntitle: {}\nstatus: draft\nowners: [team]\n---\n"


def _write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _build_corpus(root):
    # One component (sealed by default, no realizes/depends_on edges).
    _write(
        root,
        "specs/components/foo/component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "one two three\n",
    )
    # Unit files so every glob in the views has something to read.
    _write(root, "specs/components/foo/requirements/R-FOO-001.md",
           "# R-FOO-001\n\nfoo MUST work.\n")
    _write(root, "specs/components/foo/acceptance/AC-FOO-001.md",
           "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n")
    _write(root, "specs/components/foo/interface/guarantees/G-FOO-001.md",
           "# G-FOO-001\n\nfoo never fails.\n")
    _write(root, "specs/product/x.md", FM.format("P-X", "X") + "\n# X\n")
    _write(root, "specs/vars/x.md", FM.format("VAR-X", "V") + "\n# V\n")

    # The two decisions under test.
    _write(
        root,
        "specs/decisions/D1.md",
        "---\n"
        "id: D1\n"
        "title: One\n"
        "status: draft\n"
        "owners: [team]\n"
        "supersedes: D2\n"
        "---\n"
        "\n"
        "# D1\n",
    )
    _write(
        root,
        "specs/decisions/D2.md",
        "---\n"
        "id: D2\n"
        "title: Two\n"
        "status: deprecated\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# D2\n",
    )


def _connect():
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    return con


def test_ac_gqe_009_scalar_supersedes_edge_and_decision_nodes(tmp_path):
    repo_root = tmp_path.resolve()
    _build_corpus(repo_root)

    con = _connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        node_rows = con.execute(
            "SELECT id, kind FROM nodes WHERE id IN ('D1', 'D2')"
        ).fetchall()
        assert sorted(node_rows) == [("D1", "decision"), ("D2", "decision")]

        decision_ids = sorted(
            r[0] for r in con.execute(
                "SELECT id FROM nodes WHERE kind = 'decision'"
            ).fetchall()
        )
        assert decision_ids == ["D1", "D2"]

        decision_edges = con.execute(
            "SELECT source_id, target_id, edge_type FROM edges "
            "WHERE source_id IN ('D1', 'D2') OR target_id IN ('D1', 'D2') "
            "OR edge_type IN ('supersedes', 'builds_on')"
        ).fetchall()
        assert sorted(decision_edges) == [("D1", "D2", "supersedes")]
    finally:
        con.close()