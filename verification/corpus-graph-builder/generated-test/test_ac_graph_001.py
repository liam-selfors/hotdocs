# hotdocs-criterion: sha256:33f8551218b9d65c23f2fee8d80943200610fe6170f5a1f1b4bd96a7449c5a40
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(slug):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "depends_on: []\n"
        + "realizes: []\n"
        + "uses_var: []\n"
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


def capability_md(cap_id, title):
    return (
        "---\n"
        + "id: " + cap_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
        + "\n"
        + "A fixture capability.\n"
    )


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(specs / "product" / "one.md", capability_md("P-ONE", "Capability One"))
    write(specs / "product" / "two.md", capability_md("P-TWO", "Capability Two"))
    for slug in ("a", "b", "c"):
        write(specs / "components" / slug / "component.md", component_md(slug))
    write(
        specs / "vars" / "VAR-ONE.md",
        "---\n"
        + "id: VAR-ONE\n"
        + "title: Var One\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "---\n"
        + "\n"
        + "# Var One\n"
        + "\n"
        + "A fixture var.\n",
    )
    write(
        specs / "decisions" / "D1.md",
        "---\n"
        + "id: D1\n"
        + "title: Decision One\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "supersedes: []\n"
        + "builds_on: []\n"
        + "---\n"
        + "\n"
        + "# Decision One\n"
        + "\n"
        + "A fixture decision.\n",
    )
    write(
        specs / "components" / "a" / "requirements" / "R-A-001.md",
        "# R-A-001\n"
        + "\n"
        + "**R-A-001** \u2014 The component MUST do its one thing.\n",
    )
    write(
        specs / "components" / "a" / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n"
        + "\n"
        + "Covers: R-A-001\n"
        + "Kind: llm-judge\n"
        + "\n"
        + "The component does its one thing.\n",
    )


def test_ac_graph_001_nodes_hold_capabilities_components_and_vars(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    nodes = field(graph, "nodes")

    assert set(nodes.keys()) == {
        "P-ONE",
        "P-TWO",
        "comp-a",
        "comp-b",
        "comp-c",
        "VAR-ONE",
    }
    assert len(nodes) == 6

    expected_types = {
        "P-ONE": "capability",
        "P-TWO": "capability",
        "comp-a": "component",
        "comp-b": "component",
        "comp-c": "component",
        "VAR-ONE": "var",
    }
    for node_id, expected in expected_types.items():
        assert field(nodes[node_id], "type") == expected, node_id

    assert not (repo_root / "verification" / "corpus-graph.json").exists()