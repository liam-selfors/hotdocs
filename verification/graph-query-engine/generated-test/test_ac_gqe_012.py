# hotdocs-criterion: sha256:a11789a31d5df2634aeb665d21c783d78200d0aa17cee59dfd4e4ba93f887845
"""AC-GQE-012: the nodes view over the fixture corpus (R-GQE-001)."""

from pathlib import Path

import duckdb

import graph_query_engine


def _fixture_files():
    return {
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
        "specs/components/foo/requirements/R-FOO-001.md": (
            "# R-FOO-001\n\nfoo MUST work.\n"
        ),
        "specs/components/foo/requirements/R-FOO-002.md": (
            "# R-FOO-002\n\nfoo MUST stop.\n"
        ),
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
        "specs/decisions/D1.md": (
            "---\n"
            "id: D1\n"
            "title: One\n"
            "status: ratified\n"
            "owners: [team]\n"
            "---\n"
            "# D1\n"
        ),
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


def _write_fixture(repo_root: Path) -> None:
    for rel, text in _fixture_files().items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def test_ac_gqe_012_nodes_rows_exact(tmp_path):
    repo_root = tmp_path.resolve()
    _write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT id, title, status, kind, owner_component_id FROM nodes"
        ).fetchall()
    finally:
        con.close()

    actual = [tuple(r) for r in rows]
    expected = {
        ("comp-foo", "Foo", "draft", "component", None),
        ("comp-bar", "Bar", "draft", "component", None),
        ("P-X", "X", "draft", "capability", None),
        ("VAR-X", "V", "draft", "var", None),
        ("D1", "One", "ratified", "decision", None),
        ("D2", "Two", "draft", "decision", None),
        ("G-FOO-001", None, None, "guarantee", "comp-foo"),
        ("R-FOO-001", None, None, "requirement", "comp-foo"),
        ("R-FOO-002", None, None, "requirement", "comp-foo"),
        ("AC-FOO-001", None, None, "acceptance", "comp-foo"),
        ("CS-X-001", None, None, "capability_scenario", None),
        ("CS-X-002", None, None, "capability_scenario", None),
    }

    assert set(actual) == expected
    # One row per spec id: no duplicates beyond the expected set.
    assert len(actual) == len(expected)