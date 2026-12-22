# hotdocs-criterion: sha256:b8e82d98c8ee4e41c9cfa40db3843acd041f6e6313ec0643b773921669941849
"""AC-GQE-015: bundle_size over the fixture corpus plus testing.md's EXTENDED files."""

from pathlib import Path

import duckdb

import graph_query_engine


FIXTURE = {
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


FM = "---\nid: {}\ntitle: {}\nstatus: draft\nowners: [team]\n---\n"
EXTENDED = {
    "specs/components/foo/interface/library.md":
        "# Library\n\nImplements: `specs/architecture/a.md`, `SPEC_GUIDELINES.md`\n",
    "specs/components/foo/testing.md": "# Testing\n\nfixture words\n",
    "specs/components/foo/acceptance/AC-FOO-002.md":
        "# AC-FOO-002\n\nCovers: R-BAR-001\nKind: generated-test\n"
        "Given a much longer criterion text here today\n",
    "specs/components/bar/requirements/R-BAR-001.md": "# R-BAR-001\n\nbar MUST hold.\n",
    "specs/components/bar/interface/library.md": "# Library\n\nbar_api() -> None\n",
    "specs/components/baz/component.md": FM.format("comp-baz", "Baz") + "\n# Baz\n",
    "specs/components/baz/requirements/R-BAZ-001.md": "# R-BAZ-001\n\nbaz MUST run.\n",
    "specs/components/baz/acceptance/AC-BAZ-001.md":
        "# AC-BAZ-001\n\nCovers: R-BAZ-001\nKind: generated-test\n",
    "specs/architecture/a.md": FM.format("arch-a", "A") + "\n# A\n\nalpha beta gamma\n",
    "specs/architecture/b.md": FM.format("arch-b", "B") + "\n# B\n\nnot implemented here at all\n",
    "SPEC_GUIDELINES.md": "# Guide\n\nrules\n",
}


def _write(repo_root: Path, files: dict) -> None:
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def test_ac_gqe_015_bundle_size_extended_corpus(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(repo_root, FIXTURE)
    _write(repo_root, EXTENDED)

    con = duckdb.connect()
    try:
        graph_query_engine.load_views(con, repo_root)
        rows = con.execute(
            "SELECT component_id, generator_words, criterion_words_max FROM bundle_size"
        ).fetchall()
    finally:
        con.close()

    got = {
        (
            str(component_id),
            None if generator_words is None else int(generator_words),
            None if criterion_words_max is None else int(criterion_words_max),
        )
        for component_id, generator_words, criterion_words_max in rows
    }

    assert len(rows) == 3, rows
    assert got == {
        ("foo", 38, 41),
        ("bar", 12, 0),
        ("baz", 7, 11),
    }