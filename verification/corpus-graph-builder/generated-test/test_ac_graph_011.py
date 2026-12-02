# hotdocs-criterion: sha256:f8bb54b654920d50e55092d271759e169d57f867d4bfd8f6901400d6ab262297
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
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
    "A fixture component for the corpus graph.\n"
)

REQUIREMENT_MD = (
    "# R-A-001\n"
    "\n"
    "**R-A-001** \u2014 Component A MUST do its one thing.\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "do_thing() -> None\n"
    "```\n"
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_ac_graph_011_owners_and_documents(tmp_path):
    repo_root = tmp_path
    comp_dir = repo_root / "specs" / "components" / "a"
    _write(comp_dir / "component.md", COMPONENT_MD)
    _write(comp_dir / "requirements" / "R-A-001.md", REQUIREMENT_MD)
    _write(comp_dir / "interface" / "library.md", LIBRARY_MD)

    expected_texts = {
        "component.md": (comp_dir / "component.md").read_bytes().decode("utf-8"),
        "interface/library.md": (comp_dir / "interface" / "library.md").read_bytes().decode("utf-8"),
        "requirements/R-A-001.md": (comp_dir / "requirements" / "R-A-001.md").read_bytes().decode("utf-8"),
    }

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    node = nodes["comp-a"]

    owners = field(node, "owners")
    assert list(owners) == ["team-x"]

    documents = field(node, "documents")
    assert sorted(documents.keys()) == [
        "component.md",
        "interface/library.md",
        "requirements/R-A-001.md",
    ]
    for key, text in expected_texts.items():
        assert documents[key] == text, key