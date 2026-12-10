# hotdocs-criterion: sha256:9d34a7f9f2b36781415d3c372468f9ffa35df186d9823248cb508ae66e1acb36
"""AC-GRAPH-002: one edge per depends_on, realizes and uses_var relationship,
sorted by from, then to, then kind."""

from pathlib import Path

import corpus_graph_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(comp_id, title, depends_on, realizes, uses_var):
    return (
        "---\n"
        + "id: " + comp_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: [" + ", ".join(depends_on) + "]\n"
        + "realizes: [" + ", ".join(realizes) + "]\n"
        + "uses_var: [" + ", ".join(uses_var) + "]\n"
        + "sealed: false\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )


def simple_md(doc_id, title):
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
        component_md("comp-a", "Component A", ["comp-b"], ["P-ONE"], ["VAR-ONE"]),
    )
    write(
        specs / "components" / "b" / "component.md",
        component_md("comp-b", "Component B", [], [], []),
    )
    write(specs / "product" / "P-ONE.md", simple_md("P-ONE", "Capability One"))
    write(specs / "vars" / "VAR-ONE.md", simple_md("VAR-ONE", "Var One"))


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


def test_ac_graph_002_edges_exact_and_sorted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    graph = corpus_graph_builder.build_corpus_graph(repo_root)

    edges = normalize_edges(field(graph, "edges"))
    assert edges == EXPECTED

    # The order is exactly the (from, to, kind) sort.
    assert edges == sorted(edges, key=lambda e: (e["from"], e["to"], e["kind"]))

    # The serialized form carries the same edges, each with only these keys.
    as_dict = graph.to_dict()
    dict_edges = as_dict["edges"]
    assert [dict(e) for e in dict_edges] == EXPECTED
    for e in dict_edges:
        assert set(e.keys()) == {"from", "to", "kind"}

    # build_corpus_graph writes nothing.
    assert not (repo_root / "verification" / "corpus-graph.json").exists()