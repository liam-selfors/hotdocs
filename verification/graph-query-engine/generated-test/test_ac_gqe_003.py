# hotdocs-criterion: sha256:fd3e753ea4162005abcf809723be39f3a32b2efd7614ee8b0c4e4e681ea3ede7
"""AC-GQE-003: component_docs returns one row per component, frontmatter joined with raw text."""

from pathlib import Path

import duckdb

import graph_query_engine


FOO_COMPONENT = (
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
)

BAR_COMPONENT = (
    "---\n"
    "id: comp-bar\n"
    "title: Bar\n"
    "status: draft\n"
    "owners: [team]\n"
    "realizes: [P-X]\n"
    "---\n"
    "\n"
    "# Bar\n"
)

README = "# Readme\n\nNotes.\n"

FIXTURE = {
    "specs/components/foo/component.md": FOO_COMPONENT,
    "specs/components/bar/component.md": BAR_COMPONENT,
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
    "specs/product/README.md": README,
    "specs/vars/README.md": README,
    "specs/decisions/README.md": README,
}


def write_fixture(repo_root: Path) -> None:
    for rel, text in FIXTURE.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def query_dicts(con, sql):
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def test_ac_gqe_003_component_docs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = query_dicts(con, "SELECT * FROM component_docs")
    finally:
        con.close()

    assert len(rows) == 2

    foo_rows = [r for r in rows if r.get("id") == "comp-foo"]
    assert len(foo_rows) == 1
    foo = foo_rows[0]

    assert foo["title"] == "Foo"
    assert list(foo["depends_on"]) == ["comp-bar"]
    assert isinstance(foo["body"], str)
    assert "one two three" in foo["body"]

    ids = sorted(r.get("id") for r in rows)
    assert ids == ["comp-bar", "comp-foo"]