# hotdocs-criterion: sha256:985b1c87622bdbfd759234ed0cf2294e4b9ff43778056e3a535603a96f9cabd5
from pathlib import Path

import duckdb

import graph_query_engine


def _write(repo_root, rel, text):
    path = Path(repo_root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def write_fixture(repo_root):
    _write(
        repo_root,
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
        repo_root,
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
    _write(
        repo_root,
        "specs/components/foo/requirements/R-FOO-001.md",
        "# R-FOO-001\n\nfoo MUST work.\n",
    )
    _write(
        repo_root,
        "specs/components/foo/requirements/R-FOO-002.md",
        "# R-FOO-002\n\nfoo MUST stop.\n",
    )
    _write(
        repo_root,
        "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        repo_root,
        "specs/components/foo/interface/guarantees/G-FOO-001.md",
        "# G-FOO-001\n\nfoo never fails.\n",
    )
    _write(
        repo_root,
        "specs/product/x.md",
        _fm(["id: P-X", "title: X", "status: draft", "owners: [team]"])
        + "# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n",
    )
    _write(
        repo_root,
        "specs/vars/x.md",
        _fm(["id: VAR-X", "title: V", "status: draft", "owners: [team]"])
        + "# V\n",
    )
    _write(
        repo_root,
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
    _write(
        repo_root,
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
        _write(repo_root, d + "/README.md", "# Readme\n\nNotes.\n")


def test_ac_gqe_013_edges_has_exactly_ten_rows(tmp_path):
    repo_root = tmp_path
    write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT source_id, target_id, edge_type FROM edges"
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 10, rows

    expected = {
        ("comp-foo", "comp-bar", "depends_on"),
        ("comp-foo", "P-X", "realizes"),
        ("comp-bar", "P-X", "realizes"),
        ("comp-foo", "VAR-X", "uses_var"),
        ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
        ("AC-FOO-001", "R-FOO-001", "covers"),
        ("CS-X-001", "P-X", "covers"),
        ("CS-X-002", "P-X", "covers"),
        ("D2", "D1", "supersedes"),
        ("D2", "D1", "builds_on"),
    }
    assert set(tuple(r) for r in rows) == expected