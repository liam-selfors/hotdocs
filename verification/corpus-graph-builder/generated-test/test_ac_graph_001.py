# hotdocs-criterion: sha256:8574d012bf1e8c20d0cfe8d28999be844c56065c7f9d987ccf5b4fe8a5154165
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def frontmatter(lines):
    return "---\n" + "\n".join(lines) + "\n---\n"


def capability(repo_root, name, cap_id, title):
    write(
        repo_root / "specs" / "product" / (name + ".md"),
        frontmatter([
            "id: " + cap_id,
            "title: " + title,
            "status: draft",
            "owners: [pipeline-team]",
        ])
        + "\n# " + title + "\n\nA capability.\n",
    )


def component(repo_root, slug):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        frontmatter([
            "id: comp-" + slug,
            "title: Component " + slug.upper(),
            "status: draft",
            "owners: [pipeline-team]",
            "depends_on: []",
            "realizes: []",
            "uses_var: []",
            "sealed: true",
            "source_path: legacy/" + slug + "/",
        ])
        + "\n# Component " + slug.upper() + "\n\n## Purpose\n\nA component.\n",
    )


def build_fixture(repo_root):
    capability(repo_root, "one", "P-ONE", "Capability One")
    capability(repo_root, "two", "P-TWO", "Capability Two")
    for slug in ("a", "b", "c"):
        component(repo_root, slug)
    write(
        repo_root / "specs" / "vars" / "VAR-ONE.md",
        frontmatter([
            "id: VAR-ONE",
            "title: Var One",
            "status: draft",
            "owners: [pipeline-team]",
        ])
        + "\n# Var One\n\nA var declaration.\n",
    )
    write(
        repo_root / "specs" / "decisions" / "D1.md",
        frontmatter([
            "id: D1",
            "title: Decision One",
            "status: draft",
            "owners: [pipeline-team]",
        ])
        + "\n# D1\n\nA decision.\n",
    )
    write(
        repo_root / "specs" / "components" / "a" / "requirements" / "R-A-001.md",
        "# R-A-001\n\n**R-A-001** \u2014 Component A MUST do one thing.\n",
    )
    write(
        repo_root / "specs" / "components" / "a" / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n\nCovers: R-A-001\nKind: generated-test\n\n"
        "```gherkin\nGiven a thing\nWhen it runs\nThen it works\n```\n",
    )


def test_ac_graph_001_nodes_are_capabilities_components_and_vars(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    nodes = field(graph, "nodes")

    expected = {
        "P-ONE": "capability",
        "P-TWO": "capability",
        "comp-a": "component",
        "comp-b": "component",
        "comp-c": "component",
        "VAR-ONE": "var",
    }

    assert set(nodes.keys()) == set(expected.keys())
    for node_id, node_type in expected.items():
        assert field(nodes[node_id], "type") == node_type, node_id