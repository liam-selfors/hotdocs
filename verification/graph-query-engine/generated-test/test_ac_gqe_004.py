# hotdocs-criterion: sha256:acd704cd98c4c21348878eaf8a35d752f58753c2684ee71e07e1c89fb6945bd7
"""AC-GQE-004: a multi-line Purpose section is extracted in full by component_context."""

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "\n".join(lines) + "\n---\n"


PURPOSE_LINES = [
    "Line one of the qux purpose.",
    "Line two keeps going across a newline.",
    "Line three ends the purpose section.",
]


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_fixture(root):
    _write(
        root,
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
        root,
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
    _write(root, "specs/components/foo/requirements/R-FOO-001.md", "# R-FOO-001\n\nfoo MUST work.\n")
    _write(root, "specs/components/foo/requirements/R-FOO-002.md", "# R-FOO-002\n\nfoo MUST stop.\n")
    _write(
        root,
        "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        root,
        "specs/components/foo/interface/guarantees/G-FOO-001.md",
        "# G-FOO-001\n\nfoo never fails.\n",
    )
    _write(
        root,
        "specs/product/x.md",
        _fm(["id: P-X", "title: X", "status: draft", "owners: [team]"])
        + "# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n",
    )
    _write(
        root,
        "specs/vars/x.md",
        _fm(["id: VAR-X", "title: V", "status: draft", "owners: [team]"]) + "# V\n",
    )
    _write(
        root,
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
        root,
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
        _write(root, d + "/README.md", "# Readme\n\nNotes.\n")

    # The component under test: a Purpose section spanning several lines,
    # followed by another ## section.
    _write(
        root,
        "specs/components/qux/component.md",
        _fm([
            "id: comp-qux",
            "title: Qux",
            "status: draft",
            "owners: [team]",
            "sealed: true",
            "source_path: legacy/qux/",
        ])
        + "\n# Qux\n\n## Purpose\n\n"
        + "\n".join(PURPOSE_LINES)
        + "\n\n## Rules\n\nqux rules here.\n",
    )


def test_multiline_purpose_is_extracted_in_full(tmp_path):
    _write_fixture(tmp_path)
    con = duckdb.connect()
    graph_query_engine.load_views(con, tmp_path)

    rows = con.execute(
        "SELECT component_id, purpose FROM component_context WHERE component_id = 'comp-qux'"
    ).fetchall()
    assert len(rows) == 1, rows
    purpose = rows[0][1]

    assert purpose is not None
    assert purpose != ""
    assert purpose.strip() != ""
    for line in PURPOSE_LINES:
        assert line in purpose, purpose
    # The full multi-line text, verbatim, across its newlines.
    assert "\n".join(PURPOSE_LINES) in purpose
    assert purpose.strip() == "\n".join(PURPOSE_LINES)
    # It stops at the next ## section.
    assert "Rules" not in purpose
    assert "qux rules here." not in purpose