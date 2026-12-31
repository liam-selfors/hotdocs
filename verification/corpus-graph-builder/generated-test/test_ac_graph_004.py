# hotdocs-criterion: sha256:9fee703674cc5844ec7bc68a07440766e68e00cd982807168d84ad021b58bc26
from pathlib import Path

import pytest

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug, depends_on, realizes, sealed):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Component " + slug.upper(),
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: [" + ", ".join(depends_on) + "]",
        "realizes: [" + ", ".join(realizes) + "]",
        "uses_var: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/" + slug + "/")
    else:
        lines.append("sealed: false")
    lines.append("---")
    lines.append("")
    lines.append("# Component " + slug.upper())
    lines.append("")
    lines.append("## Purpose")
    lines.append("")
    lines.append("A fixture component named " + slug + ".")
    lines.append("")
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "\n".join(lines),
    )


def write_capability(repo_root, name):
    cap_id = "P-" + name.upper()
    text = "\n".join(
        [
            "---",
            "id: " + cap_id,
            "title: Capability " + name.upper(),
            "status: draft",
            "owners: [pipeline-team]",
            "---",
            "",
            "# Capability " + name.upper(),
            "",
            "A fixture capability.",
            "",
        ]
    )
    write(repo_root / "specs" / "product" / (name + ".md"), text)


def aggregates_of(graph):
    aggregates = field(graph, "aggregates")
    return aggregates


def test_orphan_rates_for_mixed_corpus(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    write_capability(repo_root, "one")
    write_capability(repo_root, "two")
    write_capability(repo_root, "three")

    write_component(repo_root, "a", [], ["P-ONE"], sealed=False)
    write_component(repo_root, "b", [], [], sealed=True)
    write_component(repo_root, "c", ["comp-b"], [], sealed=True)
    write_component(repo_root, "d", [], [], sealed=True)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    aggregates = aggregates_of(graph)

    cap_rate = field(aggregates, "orphan_capability_rate")
    comp_rate = field(aggregates, "orphan_component_rate")

    assert isinstance(cap_rate, (int, float)) and not isinstance(cap_rate, bool)
    assert isinstance(comp_rate, (int, float)) and not isinstance(comp_rate, bool)
    assert cap_rate == pytest.approx(2 / 3)
    assert comp_rate == pytest.approx(0.5)

    # The serialized form carries the same computed values.
    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_capability_rate"] == pytest.approx(2 / 3)
    assert as_dict["aggregates"]["orphan_component_rate"] == pytest.approx(0.5)

    # build_corpus_graph writes nothing.
    assert not (repo_root / "verification" / "corpus-graph.json").exists()


def test_orphan_capability_rate_zero_with_no_capabilities(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    write_component(repo_root, "solo", [], [], sealed=True)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    aggregates = aggregates_of(graph)

    cap_rate = field(aggregates, "orphan_capability_rate")
    assert isinstance(cap_rate, (int, float)) and not isinstance(cap_rate, bool)
    assert cap_rate == 0.0

    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_capability_rate"] == 0.0