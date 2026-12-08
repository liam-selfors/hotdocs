# hotdocs-criterion: sha256:4fe3154fcf7d63d89ba377ce52cb8accde0eaf7226cf80a4e548b687f8764df4
from pathlib import Path

import duckdb

import graph_query_engine


FM = "---\nid: {}\ntitle: {}\nstatus: draft\nowners: [team]\n---\n"

PURPOSE_LINES = [
    "First line of the purpose text.",
    "Second line continues the purpose here.",
    "Third line ends the purpose section.",
]


def _write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _write_fixture(root):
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
            "\n"
            "# X\n"
            "\n"
            "### CS-X-001\n"
            "Covers: P-X\n"
            "\n"
            "### CS-X-002\n"
            "Covers: P-X\n"
        ),
        "specs/vars/x.md": (
            "---\nid: VAR-X\ntitle: V\nstatus: draft\nowners: [team]\n---\n\n# V\n"
        ),
        "specs/decisions/D1.md": (
            "---\n"
            "id: D1\n"
            "title: One\n"
            "status: ratified\n"
            "owners: [team]\n"
            "last_ratified_commit: 0000000\n"
            "---\n"
            "\n"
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
            "\n"
            "# D2\n"
        ),
        "specs/product/README.md": "# Readme\n\nNotes.\n",
        "specs/vars/README.md": "# Readme\n\nNotes.\n",
        "specs/decisions/README.md": "# Readme\n\nNotes.\n",
    }
    for rel, text in files.items():
        _write(root, rel, text)


def _write_multiline_purpose_component(root):
    text = (
        "---\n"
        "id: comp-baz\n"
        "title: Baz\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/baz/\n"
        "---\n"
        "\n"
        "# Baz\n"
        "\n"
        "## Purpose\n"
        "\n"
        + "\n".join(PURPOSE_LINES)
        + "\n"
        "\n"
        "## Rules\n"
        "\n"
        "Something else entirely.\n"
    )
    _write(root, "specs/components/baz/component.md", text)


def _connect():
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    return con


def test_ac_gqe_004_multiline_purpose_is_extracted_in_full(tmp_path):
    repo_root = tmp_path
    _write_fixture(repo_root)
    _write_multiline_purpose_component(repo_root)

    con = _connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, purpose FROM component_context "
            "WHERE component_id = 'comp-baz'"
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 1, rows
    purpose = rows[0][1]

    assert purpose is not None
    assert purpose != ""
    assert purpose.strip() != ""

    # Every line of the multi-line Purpose section is present, in order.
    for line in PURPOSE_LINES:
        assert line in purpose, (line, purpose)
    assert "\n" in purpose.strip()
    assert purpose.strip() == "\n".join(PURPOSE_LINES)

    # Nothing from the following section leaks in.
    assert "Rules" not in purpose
    assert "Something else entirely." not in purpose