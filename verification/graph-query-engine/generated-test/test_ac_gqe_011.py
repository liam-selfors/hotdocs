# hotdocs-criterion: sha256:b7372e8bfb7dd4be1b416837f56aa851c9b525e2ba83783098bf680a8480ba2f
"""AC-GQE-011: bundle_size over the fixture corpus, and with dropped/added sections."""

from pathlib import Path

import duckdb
import pytest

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


def fixture_files(foo_component=FOO_COMPONENT, bar_component=BAR_COMPONENT):
    return {
        "specs/components/foo/component.md": foo_component,
        "specs/components/bar/component.md": bar_component,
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
        "specs/product/README.md": README,
        "specs/vars/README.md": README,
        "specs/decisions/README.md": README,
    }


def write_corpus(repo_root, files):
    for rel, text in files.items():
        path = Path(repo_root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def bundle_sizes(repo_root):
    con = duckdb.connect()
    try:
        con.execute("INSTALL yaml FROM community")
        con.execute("LOAD yaml")
        graph_query_engine.load_views(con, Path(repo_root))
        rows = con.execute(
            "SELECT component_id, generator_words, criterion_words_max FROM bundle_size"
        ).fetchall()
    finally:
        con.close()
    result = {}
    for component_id, generator_words, criterion_words_max in rows:
        assert component_id not in result, "duplicate row for " + repr(component_id)
        result[component_id] = (generator_words, criterion_words_max)
    return result


def test_bundle_size_fixture_corpus(tmp_path):
    write_corpus(tmp_path, fixture_files())
    sizes = bundle_sizes(tmp_path)
    assert set(sizes) == {"foo", "bar"}
    assert sizes["foo"][0] == 20
    assert sizes["foo"][1] == 16
    assert sizes["bar"][0] == 2
    assert sizes["bar"][1] == 0


def test_bundle_size_drops_rationale_and_change_log_counts_purpose(tmp_path):
    foo = FOO_COMPONENT + "\n## Rationale\n\nOld reasons here.\n"
    bar = (
        BAR_COMPONENT
        + "\n## Purpose\n\nBar holds data.\n\n## Change log\n\n- D1 added it.\n"
    )
    write_corpus(tmp_path, fixture_files(foo_component=foo, bar_component=bar))
    sizes = bundle_sizes(tmp_path)
    assert set(sizes) == {"foo", "bar"}
    assert sizes["foo"][0] == 24
    assert sizes["bar"][0] == 6