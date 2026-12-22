# hotdocs-criterion: sha256:aef13f88689db58259b00632ba2e5b0ec2595a08225119c80dc8899e52d3e7d2
"""AC-GQE-004: component_context extracts a multi-line Purpose section in full.

Given a component whose Purpose section spans multiple lines
When load_views runs and component_context is queried for it
Then purpose contains the full multi-line text, not an empty string
"""

from pathlib import Path

import duckdb

import graph_query_engine


FM = "---\nid: {}\ntitle: {}\nstatus: draft\nowners: [team]\n---\n"


def _write(repo_root: Path, rel: str, text: str) -> None:
    path = repo_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_fixture_corpus(repo_root: Path) -> None:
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
            "---\n"
            "id: VAR-X\n"
            "title: V\n"
            "status: draft\n"
            "owners: [team]\n"
            "---\n"
            "\n"
            "# V\n"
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
        _write(repo_root, rel, text)


def _component_with_purpose(comp_id: str, title: str, slug: str, body: str) -> str:
    return (
        "---\n"
        "id: " + comp_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        + body
    )


def _build_corpus(repo_root: Path) -> None:
    _write_fixture_corpus(repo_root)
    # Purpose followed by another ## section.
    _write(
        repo_root,
        "specs/components/qux/component.md",
        _component_with_purpose(
            "comp-qux",
            "Qux",
            "qux",
            "## Purpose\n"
            "\n"
            "First line of purpose.\n"
            "Second line of purpose.\n"
            "Third line here.\n"
            "\n"
            "## Rules\n"
            "\n"
            "Other text.\n",
        ),
    )
    # Purpose as the last section of the body.
    _write(
        repo_root,
        "specs/components/zed/component.md",
        _component_with_purpose(
            "comp-zed",
            "Zed",
            "zed",
            "## Purpose\n"
            "\n"
            "Alpha line.\n"
            "Beta line.\n"
            "Gamma line.\n",
        ),
    )


def _purposes(repo_root: Path) -> dict:
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, purpose FROM component_context"
        ).fetchall()
    finally:
        con.close()
    return rows


def test_multiline_purpose_followed_by_section_is_extracted_in_full(tmp_path):
    _build_corpus(tmp_path)
    rows = _purposes(tmp_path)

    matching = [r for r in rows if r[0] == "comp-qux"]
    assert len(matching) == 1, rows
    purpose = matching[0][1]

    assert purpose is not None
    assert purpose != ""
    assert purpose.strip() != ""
    assert purpose.strip() == (
        "First line of purpose.\nSecond line of purpose.\nThird line here."
    )
    assert "\n" in purpose.strip()
    assert "Rules" not in purpose
    assert "Other text." not in purpose


def test_multiline_purpose_as_last_section_is_extracted_in_full(tmp_path):
    _build_corpus(tmp_path)
    rows = _purposes(tmp_path)

    matching = [r for r in rows if r[0] == "comp-zed"]
    assert len(matching) == 1, rows
    purpose = matching[0][1]

    assert purpose is not None
    assert purpose != ""
    assert purpose.strip() == "Alpha line.\nBeta line.\nGamma line."


def test_component_context_has_one_row_per_component(tmp_path):
    _build_corpus(tmp_path)
    rows = _purposes(tmp_path)

    ids = sorted(r[0] for r in rows)
    assert ids == sorted(["comp-foo", "comp-bar", "comp-qux", "comp-zed"])