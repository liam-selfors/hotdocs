# hotdocs-criterion: sha256:042bcce4412976567d943ede474522612bbfe6492aadbb3bdea775e86dffd6b2
"""AC-GQE-011: bundle_size counts generator and criterion words per component.

Covers R-GQE-009. Exercises only the public interface: load_views on a plain
duckdb.connect() connection (no extension installed or loaded, D414), over the
fixture corpus of specs/architecture/graph-query-engine-fixture.md written
under a temporary repo_root.
"""

from pathlib import Path

import duckdb

import graph_query_engine


def _fm(lines):
    return "---\n" + "".join(line + "\n" for line in lines) + "---\n"


def fixture_files():
    return {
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
        "specs/components/foo/requirements/R-FOO-001.md":
            "# R-FOO-001\n\nfoo MUST work.\n",
        "specs/components/foo/requirements/R-FOO-002.md":
            "# R-FOO-002\n\nfoo MUST stop.\n",
        "specs/components/foo/acceptance/AC-FOO-001.md":
            "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
        "specs/components/foo/interface/guarantees/G-FOO-001.md":
            "# G-FOO-001\n\nfoo never fails.\n",
        "specs/product/x.md": _fm([
            "id: P-X",
            "title: X",
            "status: draft",
            "owners: [team]",
        ]) + "\n# X\n\n### CS-X-001\nCovers: P-X\n\n### CS-X-002\nCovers: P-X\n",
        "specs/vars/x.md": _fm([
            "id: VAR-X",
            "title: V",
            "status: draft",
            "owners: [team]",
        ]) + "\n# V\n",
        "specs/decisions/D1.md": _fm([
            "id: D1",
            "title: One",
            "status: ratified",
            "owners: [team]",
            "last_ratified_commit: 0000000",
        ]) + "\n# D1\n",
        "specs/decisions/D2.md": _fm([
            "id: D2",
            "title: Two",
            "status: draft",
            "owners: [team]",
            "supersedes: D1",
            "builds_on: [D1]",
        ]) + "\n# D2\n",
        "specs/product/README.md": "# Readme\n\nNotes.\n",
        "specs/vars/README.md": "# Readme\n\nNotes.\n",
        "specs/decisions/README.md": "# Readme\n\nNotes.\n",
    }


def write_corpus(repo_root: Path, files: dict) -> None:
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def bundle_sizes(repo_root: Path) -> dict:
    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, generator_words, criterion_words_max FROM bundle_size"
        ).fetchall()
    finally:
        con.close()
    result = {}
    for component_id, generator_words, criterion_words_max in rows:
        assert component_id not in result, "more than one row for " + repr(component_id)
        result[component_id] = (int(generator_words), int(criterion_words_max))
    return result


def test_bundle_size_on_fixture_corpus(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_corpus(repo_root, fixture_files())

    sizes = bundle_sizes(repo_root)

    assert set(sizes) == {"foo", "bar"}
    assert sizes["foo"] == (20, 16)
    assert sizes["bar"] == (2, 0)


def test_bundle_size_drops_rationale_and_counts_dependency_purpose(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    files = fixture_files()
    files["specs/components/foo/component.md"] += (
        "\n"
        "## Rationale\n"
        "\n"
        "Old reasons here.\n"
    )
    files["specs/components/bar/component.md"] += (
        "\n"
        "## Purpose\n"
        "\n"
        "Bar holds data.\n"
        "\n"
        "## Change log\n"
        "\n"
        "- D1 added it.\n"
    )
    write_corpus(repo_root, files)

    sizes = bundle_sizes(repo_root)

    assert "foo" in sizes and "bar" in sizes
    assert sizes["foo"][0] == 24
    assert sizes["bar"][0] == 6