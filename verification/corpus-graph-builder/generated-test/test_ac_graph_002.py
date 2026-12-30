# hotdocs-criterion: sha256:d3ac8129017b669eae9544b23a9782c696ee30bf953ffa53afb235ef5ddf479c
from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(slug, depends_on, realizes, uses_var):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug.upper() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: [" + ", ".join(depends_on) + "]\n"
        + "realizes: [" + ", ".join(realizes) + "]\n"
        + "uses_var: [" + ", ".join(uses_var) + "]\n"
        + "sealed: false\n"
        + "---\n"
        + "\n"
        + "# Component " + slug + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )


def simple_doc(doc_id, title):
    return (
        "---\n"
        + "id: " + doc_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
        + "\n"
        + "A fixture document.\n"
    )


def build_fixture(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "components" / "a" / "component.md",
        component_md("a", ["comp-b"], ["P-ONE"], ["VAR-ONE"]),
    )
    write(
        specs / "components" / "b" / "component.md",
        component_md("b", [], [], []),
    )
    write(specs / "product" / "one.md", simple_doc("P-ONE", "Capability One"))
    write(specs / "vars" / "one.md", simple_doc("VAR-ONE", "Var One"))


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


def test_ac_graph_002_edges_one_per_relationship_sorted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    edges = normalize_edges(list(field(graph, "edges")))
    assert edges == EXPECTED

    # Sorted by from, then to, then kind (plain Python string order).
    assert edges == sorted(edges, key=lambda e: (e["from"], e["to"], e["kind"]))

    # The dict form carries exactly the same edges, with no extra keys.
    as_dict = graph.to_dict()
    dict_edges = as_dict["edges"]
    assert [dict(e) for e in dict_edges] == EXPECTED
    for e in dict_edges:
        assert set(e.keys()) == {"from", "to", "kind"}

    # build_corpus_graph writes nothing.
    assert not (repo_root / "verification" / "corpus-graph.json").exists()