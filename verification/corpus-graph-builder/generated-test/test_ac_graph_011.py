# hotdocs-criterion: sha256:e13435428ad07cb29c542387d9de5eceb3f54074d7b1f35ad2388b061d5f83f1
"""AC-GRAPH-011 (covers R-GRAPH-003): a component node carries its
frontmatter owners and every .md document under its directory, keyed by
the path relative to that directory, each mapped to the file's whole text.
"""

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
    "Component A exists so a test can read its documents.\n"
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
    "do_thing(x: int) -> int\n"
    "```\n"
    "\n"
    "Returns its argument unchanged.\n"
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def _build_fixture(repo_root: Path) -> None:
    comp_dir = repo_root / "specs" / "components" / "a"
    _write(comp_dir / "component.md", COMPONENT_MD)
    _write(comp_dir / "requirements" / "R-A-001.md", REQUIREMENT_MD)
    _write(comp_dir / "interface" / "library.md", LIBRARY_MD)


def test_ac_graph_011_owners_and_documents(tmp_path):
    repo_root = tmp_path
    _build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    nodes = field(graph, "nodes")
    assert "comp-a" in nodes
    node = nodes["comp-a"]

    owners = field(node, "owners")
    assert list(owners) == ["team-x"]

    documents = field(node, "documents")
    assert set(documents.keys()) == {
        "component.md",
        "interface/library.md",
        "requirements/R-A-001.md",
    }
    assert documents["component.md"] == COMPONENT_MD
    assert documents["interface/library.md"] == LIBRARY_MD
    assert documents["requirements/R-A-001.md"] == REQUIREMENT_MD

    # The serialized shape agrees with the in-memory node.
    as_dict = graph.to_dict()
    node_dict = as_dict["nodes"]["comp-a"]
    assert node_dict["owners"] == ["team-x"]
    assert node_dict["documents"] == {
        "component.md": COMPONENT_MD,
        "interface/library.md": LIBRARY_MD,
        "requirements/R-A-001.md": REQUIREMENT_MD,
    }
    assert list(node_dict["documents"].keys()) == sorted(node_dict["documents"].keys())