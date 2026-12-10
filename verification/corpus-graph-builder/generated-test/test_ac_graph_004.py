# hotdocs-criterion: sha256:c0a007cfca2a39adbc857189bacd05366764eb8af22c00e9cee82b94d0b4be6d
"""AC-GRAPH-004: corpus-wide orphan rates are computed aggregates (R-GRAPH-004)."""

from pathlib import Path

import pytest

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, depends_on="[]", realizes="[]", uses_var="[]"):
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: " + depends_on + "\n"
        + "realizes: " + realizes + "\n"
        + "uses_var: " + uses_var + "\n"
        + "sealed: false\n"
        + "---\n"
        + "\n"
        + "# Component " + slug.upper() + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )
    _write(Path(repo_root) / "specs" / "components" / slug / "component.md", text)


def _capability(repo_root, name):
    text = (
        "---\n"
        + "id: P-" + name.upper() + "\n"
        + "title: Capability " + name.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "---\n"
        + "\n"
        + "# Capability " + name.upper() + "\n"
        + "\n"
        + "A fixture capability.\n"
    )
    _write(Path(repo_root) / "specs" / "product" / (name + ".md"), text)


def _aggregates(repo_root):
    graph = corpus_graph_builder.build_corpus_graph(Path(repo_root))
    return field(graph, "aggregates")


def test_orphan_rates_are_computed_over_the_corpus(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    _capability(repo_root, "one")
    _capability(repo_root, "two")
    _capability(repo_root, "three")

    _component(repo_root, "a", realizes="[P-ONE]")
    _component(repo_root, "b")
    _component(repo_root, "c", depends_on="[comp-b]")
    _component(repo_root, "d")

    aggregates = _aggregates(repo_root)

    capability_rate = field(aggregates, "orphan_capability_rate")
    component_rate = field(aggregates, "orphan_component_rate")

    assert isinstance(capability_rate, (int, float)) and not isinstance(capability_rate, bool)
    assert isinstance(component_rate, (int, float)) and not isinstance(component_rate, bool)
    # P-TWO and P-THREE have no incoming realizes edge: 2 of 3.
    assert capability_rate == pytest.approx(2 / 3)
    # comp-c and comp-d are orphaned; comp-a realizes, comp-b is depended on: 2 of 4.
    assert component_rate == pytest.approx(0.5)


def test_orphan_capability_rate_is_zero_with_no_capabilities(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "specs" / "product").mkdir(parents=True)

    _component(repo_root, "solo")

    aggregates = _aggregates(repo_root)

    capability_rate = field(aggregates, "orphan_capability_rate")
    assert isinstance(capability_rate, (int, float)) and not isinstance(capability_rate, bool)
    assert capability_rate == 0.0