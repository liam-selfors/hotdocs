# hotdocs-criterion: sha256:235f9b52978b75a477e150355143e4211960895b802faded31b2c10398ce949b
"""AC-GRAPH-005: the corpus graph includes the orphan-var rate as a computed aggregate."""

from pathlib import Path

import pytest

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _var_doc(var_id, title):
    return (
        "---\n"
        + "id: " + var_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "---\n"
        + "\n"
        + "# " + var_id + "\n"
        + "\n"
        + "A declared variable.\n"
    )


def _write_component(repo_root, slug, uses_var):
    comp_dir = repo_root / "specs" / "components" / slug
    _write(
        comp_dir / "component.md",
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug + "\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: [" + ", ".join(uses_var) + "]\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# Component " + slug + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-A-001.md",
        "# R-A-001\n"
        + "\n"
        + "**R-A-001** — The component MUST do its job.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        + "\n"
        + "Covers: R-A-001\n"
        + "Kind: llm-judge\n"
        + "\n"
        + "```gherkin\n"
        + "Given the component\n"
        + "When it runs\n"
        + "Then it does its job\n"
        + "```\n",
    )


def _orphan_var_rate(graph):
    aggregates = field(graph, "aggregates")
    return field(aggregates, "orphan_var_rate")


def test_orphan_var_rate_two_of_three(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(repo_root / "specs" / "vars" / "VAR-ONE.md", _var_doc("VAR-ONE", "Var one"))
    _write(repo_root / "specs" / "vars" / "VAR-TWO.md", _var_doc("VAR-TWO", "Var two"))
    _write(repo_root / "specs" / "vars" / "VAR-THREE.md", _var_doc("VAR-THREE", "Var three"))
    _write_component(repo_root, "a", ["VAR-ONE"])

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    rate = _orphan_var_rate(graph)
    assert isinstance(rate, float)
    assert rate == pytest.approx(2 / 3)

    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_var_rate"] == pytest.approx(2 / 3)


def test_orphan_var_rate_zero_without_vars_directory(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_component(repo_root, "a", [])
    assert not (repo_root / "specs" / "vars").exists()

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    rate = _orphan_var_rate(graph)
    assert rate == 0.0
    assert isinstance(rate, float)

    as_dict = graph.to_dict()
    assert as_dict["aggregates"]["orphan_var_rate"] == 0.0