# hotdocs-criterion: sha256:9d45ee0578c4be2f2bd11874ef472adf8ad263a4eb7ff4b148380b386251fe04
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_ac_graph_011_owners_and_documents(tmp_path):
    repo_root = Path(tmp_path)
    comp_dir = repo_root / "specs" / "components" / "a"

    component_text = (
        "---\n"
        "id: comp-a\n"
        "title: Component A\n"
        "status: draft\n"
        "owners: [team-x]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/a/\n"
        "---\n"
        "\n"
        "# Component A\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Component A exists for a fixture.\n"
    )
    requirement_text = (
        "# R-A-001\n"
        "\n"
        "**R-A-001** \u2014 Component A MUST do its one thing.\n"
    )
    library_text = (
        "# Library\n"
        "\n"
        "```\n"
        "do_thing() -> None\n"
        "```\n"
    )

    write(comp_dir / "component.md", component_text)
    write(comp_dir / "requirements" / "R-A-001.md", requirement_text)
    write(comp_dir / "interface" / "library.md", library_text)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    node = nodes["comp-a"]

    owners = field(node, "owners")
    assert list(owners) == ["team-x"]

    documents = field(node, "documents")
    documents = dict(documents)
    assert sorted(documents.keys()) == [
        "component.md",
        "interface/library.md",
        "requirements/R-A-001.md",
    ]
    assert documents["component.md"] == component_text
    assert documents["interface/library.md"] == library_text
    assert documents["requirements/R-A-001.md"] == requirement_text