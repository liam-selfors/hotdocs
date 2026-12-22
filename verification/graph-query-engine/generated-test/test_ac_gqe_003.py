# hotdocs-criterion: sha256:039b1cdbd3286af81a7a5bf3f8c3a551275dbfc1657e5cedb62c61983141b924
"""AC-GQE-003: component_docs returns one row per component, frontmatter
fields joined with the component.md full raw text."""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


FIXTURE = {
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
    "specs/components/foo/requirements/R-FOO-001.md": "# R-FOO-001\n\nfoo MUST work.\n",
    "specs/components/foo/requirements/R-FOO-002.md": "# R-FOO-002\n\nfoo MUST stop.\n",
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


def _write_fixture(repo_root: Path):
    for rel, text in FIXTURE.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def test_ac_gqe_003_component_docs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    con = duckdb.connect()
    graph_query_engine.load_views(con, repo_root)

    cur = con.execute("SELECT * FROM component_docs")
    rows = cur.fetchall()
    columns = [d[0] for d in cur.description]

    assert len(rows) == 2

    for name in ("id", "title", "depends_on", "body"):
        assert name in columns, (name, columns)

    records = [dict(zip(columns, row)) for row in rows]
    assert sorted(r["id"] for r in records) == ["comp-bar", "comp-foo"]

    foo = next(r for r in records if r["id"] == "comp-foo")
    assert foo["title"] == "Foo"
    assert list(foo["depends_on"]) == ["comp-bar"]
    assert isinstance(foo["body"], str)
    assert "one two three" in foo["body"]