# hotdocs-criterion: sha256:04e74b2d611e4a7d5accb3ed57fc4cd0c5c6c5adad09edc8dc977e9006251e4c
from pathlib import Path

import pytest

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug, uses_var):
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: [" + ", ".join(uses_var) + "]\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# Component " + slug.upper() + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )
    write(repo_root / "specs" / "components" / slug / "component.md", text)


def write_var(repo_root, var_id):
    text = (
        "---\n"
        + "id: " + var_id + "\n"
        + "title: Variable " + var_id + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "---\n"
        + "\n"
        + "# " + var_id + "\n"
        + "\n"
        + "A fixture variable declaration.\n"
    )
    write(repo_root / "specs" / "vars" / (var_id + ".md"), text)


def orphan_var_rate(graph):
    aggregates = field(graph, "aggregates")
    return field(aggregates, "orphan_var_rate")


def test_orphan_var_rate_two_of_three_vars_unused(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    for var_id in ("VAR-ONE", "VAR-TWO", "VAR-THREE"):
        write_var(repo_root, var_id)
    write_component(repo_root, "a", ["VAR-ONE"])

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    rate = orphan_var_rate(graph)
    assert isinstance(rate, float)
    assert rate == pytest.approx(2 / 3)

    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_var_rate"] == pytest.approx(2 / 3)


def test_orphan_var_rate_zero_without_vars_directory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, "a", [])
    assert not (repo_root / "specs" / "vars").exists()

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    rate = orphan_var_rate(graph)
    assert isinstance(rate, float)
    assert rate == 0.0

    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_var_rate"] == 0.0