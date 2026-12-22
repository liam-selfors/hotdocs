# hotdocs-criterion: sha256:dae70029d8378013f7ff9ed272a7ea71c7de95cb15bc56a48868af11feeeb107
"""AC-GQE-018: README files have no nodes row; any other unmatched file has id ""."""

from pathlib import Path

import duckdb

import graph_query_engine


def _write(repo_root: Path, rel: str, text: str) -> None:
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_fixture(repo_root: Path) -> None:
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
    for rel, text in files.items():
        _write(repo_root, rel, text)


def _kind_counts(con):
    rows = con.execute("SELECT kind, count(*) FROM nodes GROUP BY kind").fetchall()
    return {kind: count for kind, count in rows}


def test_readme_in_unit_dirs_has_no_row(tmp_path):
    repo_root = tmp_path.resolve()
    _write_fixture(repo_root)
    readme = "# Notes\n\nCovers: R-FOO-001\n"
    _write(repo_root, "specs/components/foo/requirements/README.md", readme)
    _write(repo_root, "specs/components/foo/acceptance/README.md", readme)
    _write(repo_root, "specs/components/foo/interface/guarantees/README.md", readme)

    con = duckdb.connect()
    graph_query_engine.load_views(con, repo_root)

    counts = _kind_counts(con)
    assert counts.get("requirement", 0) == 2
    assert counts.get("acceptance", 0) == 1
    assert counts.get("guarantee", 0) == 1

    bad = con.execute(
        "SELECT count(*) FROM nodes WHERE id IS NULL OR id = ''"
    ).fetchone()[0]
    assert bad == 0

    req_ids = sorted(
        r[0] for r in con.execute(
            "SELECT id FROM nodes WHERE kind = 'requirement'"
        ).fetchall()
    )
    assert req_ids == ["R-FOO-001", "R-FOO-002"]


def test_other_unmatched_file_has_empty_id(tmp_path):
    repo_root = tmp_path.resolve()
    _write_fixture(repo_root)
    _write(repo_root, "specs/components/foo/requirements/notes.md", "# Notes\n")

    con = duckdb.connect()
    graph_query_engine.load_views(con, repo_root)

    req_ids = [
        r[0] for r in con.execute(
            "SELECT id FROM nodes WHERE kind = 'requirement'"
        ).fetchall()
    ]
    assert len(req_ids) == 3
    assert req_ids.count("") == 1
    assert sorted(i for i in req_ids if i != "") == ["R-FOO-001", "R-FOO-002"]