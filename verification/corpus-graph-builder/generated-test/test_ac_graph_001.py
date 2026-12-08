# hotdocs-criterion: sha256:8a031a701ec07f2d89f83751d611727ae118bbda3ba510cbaf6b4bb31c727b8c
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def frontmatter(lines):
    return "---\n" + "\n".join(lines) + "\n---\n"


def component_doc(slug):
    return (
        frontmatter([
            "id: " + "comp-" + slug,
            "title: " + "Component " + slug.upper(),
            "status: draft",
            "owners: [test-team]",
            "depends_on: []",
            "realizes: []",
            "uses_var: []",
            "sealed: true",
            "source_path: " + "legacy/" + slug + "/",
        ])
        + "\n# Component " + slug.upper() + "\n\n## Purpose\n\nA test component.\n"
    )


def build_fixture(repo_root):
    specs = repo_root / "specs"

    write(
        specs / "product" / "one.md",
        frontmatter([
            "id: P-ONE",
            "title: Capability One",
            "status: draft",
            "owners: [test-team]",
        ])
        + "\n# Capability One\n\nThe first capability.\n",
    )
    write(
        specs / "product" / "two.md",
        frontmatter([
            "id: P-TWO",
            "title: Capability Two",
            "status: draft",
            "owners: [test-team]",
        ])
        + "\n# Capability Two\n\nThe second capability.\n",
    )

    for slug in ["a", "b", "c"]:
        write(specs / "components" / slug / "component.md", component_doc(slug))

    write(
        specs / "components" / "a" / "requirements" / "R-A-001.md",
        "# R-A-001\n\n**R-A-001** \u2014 Component a MUST do one thing.\n",
    )
    write(
        specs / "components" / "a" / "acceptance" / "AC-A-001.md",
        "# AC-A-001\n\nCovers: R-A-001\nKind: llm-judge\n\n"
        "```gherkin\nGiven a thing\nWhen it runs\nThen it does one thing\n```\n",
    )

    write(
        specs / "vars" / "VAR-ONE.md",
        frontmatter([
            "id: VAR-ONE",
            "title: Var One",
            "status: draft",
            "owners: [test-team]",
        ])
        + "\n# Var One\n\nA test variable.\n",
    )

    write(
        specs / "decisions" / "D1.md",
        frontmatter([
            "id: D1",
            "title: Decision One",
            "status: draft",
            "owners: [test-team]",
        ])
        + "\n# Decision One\n\nA test decision.\n",
    )


def test_ac_graph_001_nodes_are_capabilities_components_and_vars(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)
    nodes = field(graph, "nodes")

    expected_types = {
        "P-ONE": "capability",
        "P-TWO": "capability",
        "comp-a": "component",
        "comp-b": "component",
        "comp-c": "component",
        "VAR-ONE": "var",
    }

    assert set(nodes.keys()) == set(expected_types.keys())
    for node_id, expected_type in expected_types.items():
        assert field(nodes[node_id], "type") == expected_type, node_id