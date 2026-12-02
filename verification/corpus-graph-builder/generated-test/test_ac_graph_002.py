# hotdocs-criterion: sha256:d720ace6c23b33eda21cc03ead3e6887496d49983cb92b8f58d1c553b6ea785e
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def frontmatter(lines):
    return "---\n" + "\n".join(lines) + "\n---\n"


def build_fixture(repo_root):
    specs = repo_root / "specs"

    write(
        specs / "components" / "a" / "component.md",
        frontmatter(
            [
                "id: comp-a",
                "title: Component A",
                "status: draft",
                "owners: [pipeline-team]",
                "depends_on: [comp-b]",
                "realizes: [P-ONE]",
                "uses_var: [VAR-ONE]",
                "sealed: false",
            ]
        )
        + "\n# Component A\n\n## Purpose\n\nComponent A does a thing.\n",
    )

    write(
        specs / "components" / "b" / "component.md",
        frontmatter(
            [
                "id: comp-b",
                "title: Component B",
                "status: draft",
                "owners: [pipeline-team]",
                "depends_on: []",
                "realizes: []",
                "uses_var: []",
                "sealed: true",
                "source_path: legacy/b/",
            ]
        )
        + "\n# Component B\n\n## Purpose\n\nComponent B does another thing.\n",
    )

    write(
        specs / "product" / "one.md",
        frontmatter(
            [
                "id: P-ONE",
                "title: Capability One",
                "status: draft",
                "owners: [pipeline-team]",
            ]
        )
        + "\n# Capability One\n\nThe first capability.\n",
    )

    write(
        specs / "vars" / "one.md",
        frontmatter(
            [
                "id: VAR-ONE",
                "title: Var One",
                "status: draft",
                "owners: [pipeline-team]",
            ]
        )
        + "\n# VAR-ONE\n\nThe first var.\n",
    )


def normalize_edges(edges):
    return [
        {
            "from": field(e, "from"),
            "to": field(e, "to"),
            "kind": field(e, "kind"),
        }
        for e in edges
    ]


EXPECTED = [
    {"from": "comp-a", "to": "P-ONE", "kind": "realizes"},
    {"from": "comp-a", "to": "VAR-ONE", "kind": "uses_var"},
    {"from": "comp-a", "to": "comp-b", "kind": "depends_on"},
]


def test_ac_graph_002_edges_exactly_one_per_relationship_sorted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    edges = list(field(graph, "edges"))
    assert normalize_edges(edges) == EXPECTED

    # Edges carry exactly the three keys and nothing else, in the dict form.
    as_dict = graph.to_dict()
    dict_edges = as_dict["edges"]
    assert dict_edges == EXPECTED

    # Sorted by from, then to, then kind.
    keys = [(e["from"], e["to"], e["kind"]) for e in dict_edges]
    assert keys == sorted(keys)

    # build_corpus_graph writes nothing.
    assert not (repo_root / "verification" / "corpus-graph.json").exists()