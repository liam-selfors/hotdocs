# hotdocs-criterion: sha256:4ec1b84b282a4f5451a60df0a01382eff7f7c7cc4c68c750fa22a385a9a61aa9
"""AC-GQE-011: bundle_size counts the generator's and test author's words.

Covers: R-GQE-009
"""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def _fixture_files():
    files = {}
    files["specs/components/foo/component.md"] = (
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
        + "\n# Foo\n\none two three\n"
    )
    files["specs/components/bar/component.md"] = (
        _fm([
            "id: comp-bar",
            "title: Bar",
            "status: draft",
            "owners: [team]",
            "realizes: [P-X]",
        ])
        + "\n# Bar\n"
    )
    files["specs/components/foo/requirements/R-FOO-001.md"] = "# R-FOO-001\n\nfoo MUST work.\n"
    files["specs/components/foo/requirements/R-FOO-002.md"] = "# R-FOO-002\n\nfoo MUST stop.\n"
    files["specs/components/foo/acceptance/AC-FOO-001.md"] = (
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    files["specs/components/foo/interface/guarantees/G-FOO-001.md"] = (
        "# G-FOO-001\n\nfoo never fails.\n"
    )
    files["specs/product/x.md"] = (
        _fm(["id: P-X", "title: X", "status: draft", "owners: [team]"])
        + "# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n"
    )
    files["specs/vars/x.md"] = (
        _fm(["id: VAR-X", "title: V", "status: draft", "owners: [team]"]) + "# V\n"
    )
    files["specs/decisions/D1.md"] = (
        _fm(["id: D1", "title: One", "status: ratified", "owners: [team]"]) + "# D1\n"
    )
    files["specs/decisions/D2.md"] = (
        _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ])
        + "# D2\n"
    )
    for d in ("specs/product", "specs/vars", "specs/decisions"):
        files[d + "/README.md"] = "# Readme\n\nNotes.\n"
    return files


def _write(repo_root: Path, files):
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def _bundle_size(repo_root: Path):
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, generator_words, criterion_words_max FROM bundle_size"
        ).fetchall()
    finally:
        con.close()
    return {r[0]: (int(r[1]), int(r[2])) for r in rows}


def test_fixture_corpus_bundle_size(tmp_path):
    _write(tmp_path, _fixture_files())

    sizes = _bundle_size(tmp_path)

    assert set(sizes) == {"foo", "bar"}
    assert sizes["foo"] == (20, 16)
    assert sizes["bar"] == (2, 0)


def test_dropped_sections_and_dependency_purpose(tmp_path):
    files = _fixture_files()
    files["specs/components/foo/component.md"] += "\n## Rationale\n\nOld reasons here.\n"
    files["specs/components/bar/component.md"] += (
        "\n## Purpose\n\nBar holds data.\n\n## Change log\n\n- D1 added it.\n"
    )
    _write(tmp_path, files)

    sizes = _bundle_size(tmp_path)

    assert sizes["foo"][0] == 24
    assert sizes["bar"][0] == 6