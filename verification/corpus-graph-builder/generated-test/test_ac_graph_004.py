# hotdocs-criterion: sha256:e24401824076c59730adfa531b92d2f57fcc541f95e68c51d29dac1b0bbcdf65
import pytest
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def flow(items):
    return "[" + ", ".join(items) + "]"


def write_component(repo_root, slug, depends_on=(), realizes=(), uses_var=()):
    comp_dir = Path(repo_root) / "specs" / "components" / slug
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: " + flow(depends_on) + "\n"
        + "realizes: " + flow(realizes) + "\n"
        + "uses_var: " + flow(uses_var) + "\n"
        + "sealed: false\n"
        + "---\n"
        + "\n"
        + "# Component " + slug.upper() + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component named " + slug + ".\n"
    )
    (comp_dir / "component.md").write_text(text, encoding="utf-8")


def write_capability(repo_root, name):
    product_dir = Path(repo_root) / "specs" / "product"
    product_dir.mkdir(parents=True, exist_ok=True)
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
    (product_dir / (name + ".md")).write_text(text, encoding="utf-8")


def test_orphan_rates_computed_over_mixed_corpus(tmp_path):
    repo_root = tmp_path
    write_capability(repo_root, "one")
    write_capability(repo_root, "two")
    write_capability(repo_root, "three")
    write_component(repo_root, "a", realizes=["P-ONE"])
    write_component(repo_root, "b")
    write_component(repo_root, "c", depends_on=["comp-b"])
    write_component(repo_root, "d")

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    aggregates = field(graph, "aggregates")

    cap_rate = field(aggregates, "orphan_capability_rate")
    comp_rate = field(aggregates, "orphan_component_rate")

    assert cap_rate == pytest.approx(2 / 3)
    assert comp_rate == pytest.approx(0.5)


def test_orphan_capability_rate_zero_with_no_capabilities(tmp_path):
    repo_root = tmp_path
    write_component(repo_root, "solo")

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    aggregates = field(graph, "aggregates")

    cap_rate = field(aggregates, "orphan_capability_rate")
    assert cap_rate == 0.0
    assert isinstance(cap_rate, float)