# hotdocs-criterion: sha256:4ed327e94708e863d25189073b65848779bf0bc1bbbde811a7511d66254e1d84
"""AC-GQE-009: a scalar `supersedes: D2` line yields exactly one supersedes edge,
and both decisions (one deprecated) appear as `decision` nodes."""

from pathlib import Path

import duckdb

import graph_query_engine


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _build_corpus(repo_root: Path) -> None:
    _write(
        repo_root,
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
        "# Foo\n",
    )
    _write(
        repo_root,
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
        repo_root,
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


def test_ac_gqe_009_scalar_supersedes_edge_and_decision_nodes(tmp_path):
    repo_root = tmp_path.resolve()
    _build_corpus(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)

        decision_rows = con.execute(
            "SELECT id, kind FROM nodes WHERE id IN ('D1', 'D2')"
        ).fetchall()
        assert sorted(decision_rows) == [("D1", "decision"), ("D2", "decision")]

        kinds_of_decisions = con.execute(
            "SELECT id FROM nodes WHERE kind = 'decision'"
        ).fetchall()
        assert sorted(r[0] for r in kinds_of_decisions) == ["D1", "D2"]

        edges = con.execute(
            "SELECT source_id, target_id, edge_type FROM edges"
        ).fetchall()
        assert sorted(edges) == [("D1", "D2", "supersedes")]
    finally:
        con.close()