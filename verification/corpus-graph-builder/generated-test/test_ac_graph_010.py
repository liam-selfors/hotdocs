# hotdocs-criterion: sha256:007e7694772804e927d364a35713dff18a3906c403fabd2878cdd00af8e87efd
"""AC-GRAPH-010: build_corpus_graph loads graph-query-engine by file path.

Given a repo_root holding comp-a and no gen/ directory, with every sys.path
entry that names graph-query-engine removed and graph_query_engine popped
from sys.modules, build_corpus_graph(repo_root) still returns a graph whose
nodes include comp-a.
"""

import sys
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    component_md = (
        "---\n"
        + "id: comp-a\n"
        + "title: Component A\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: []\n"
        + "sealed: true\n"
        + "source_path: legacy/a/\n"
        + "---\n"
        + "\n"
        + "# Component A\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "a" / "component.md", component_md)


def test_ac_graph_010_loads_graph_query_engine_by_path(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    assert not (repo_root / "gen").exists()

    stripped_path = [p for p in sys.path if "graph-query-engine" not in str(p)]
    monkeypatch.setattr(sys, "path", stripped_path)
    monkeypatch.delitem(sys.modules, "graph_query_engine", raising=False)

    assert not any("graph-query-engine" in str(p) for p in sys.path)
    assert "graph_query_engine" not in sys.modules

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes