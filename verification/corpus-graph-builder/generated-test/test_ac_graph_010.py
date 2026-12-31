# hotdocs-criterion: sha256:da82044987242936268b1292db6617a4cf2c7984fbf95c58a0e03df37ec074b8
"""AC-GRAPH-010: build_corpus_graph loads graph-query-engine by file path.

With no gen/ directory under repo_root, every sys.path entry naming
graph-query-engine removed and graph_query_engine popped from sys.modules,
build_corpus_graph(repo_root) still returns a graph whose nodes include
comp-a. A bare `import graph_query_engine` would fail here.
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
    comp_dir = repo_root / "specs" / "components" / "a"
    _write(
        comp_dir / "component.md",
        "---\n"
        + "id: comp-a\n"
        + "title: Component A\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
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
        + "A fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-A-001.md",
        "# R-A-001\n"
        + "\n"
        + "**R-A-001** — The component MUST exist.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        + "\n"
        + "Covers: R-A-001\n"
        + "Kind: llm-judge\n"
        + "\n"
        + "The component exists.\n",
    )


def test_ac_graph_010_loads_graph_query_engine_by_path(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)
    assert not (repo_root / "gen").exists()

    filtered = [
        entry
        for entry in sys.path
        if "graph-query-engine" not in str(entry)
        and "graph_query_engine" not in str(entry)
    ]
    monkeypatch.setattr(sys, "path", filtered)
    monkeypatch.delitem(sys.modules, "graph_query_engine", raising=False)

    assert not any("graph-query-engine" in str(e) for e in sys.path)
    assert "graph_query_engine" not in sys.modules

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    assert field(nodes["comp-a"], "type") == "component"