# hotdocs-criterion: sha256:cb2789ab82072584dee5193cb1cd4a6080948b5d0c4b5bb7f45df09a7cf4a9c9
"""AC-DOCS-010: filterGraph hides nodes whose id lacks the query (case-insensitive,
untrimmed, id only) and edges with a hidden or missing end."""

import pytest

import docs_site_renderer  # noqa: F401  (module under test; asset lives beside it)


NODES = [
    {"id": "comp-Alpha", "type": "component"},
    {"id": "comp-beta", "type": "component"},
    {"id": "P-ALPHA-CAP", "type": "capability"},
]

EDGES = [
    {"from": "comp-Alpha", "to": "comp-beta", "kind": "depends_on"},
    {"from": "comp-Alpha", "to": "P-ALPHA-CAP", "kind": "realizes"},
    {"from": "comp-beta", "to": "missing", "kind": "depends_on"},
]


CASES = [
    ("ALPHA", False, True, False, [True, False, True]),
    ("comp-", False, False, True, [False, True, True]),
    ("", False, False, False, [False, False, True]),
    ("zzz", True, True, True, [True, True, True]),
    ("component", True, True, True, [True, True, True]),
    (" alpha", True, True, True, [True, True, True]),
]


@pytest.mark.parametrize(
    "query, h_alpha, h_beta, h_cap, hidden_edges",
    CASES,
    ids=[repr(c[0]) for c in CASES],
)
def test_filter_graph_table(asset_runner, query, h_alpha, h_beta, h_cap, hidden_edges):
    run = asset_runner("static/app.js")
    result = run("filterGraph", [NODES, EDGES, query])
    assert result == {
        "hiddenNodes": {
            "comp-Alpha": h_alpha,
            "comp-beta": h_beta,
            "P-ALPHA-CAP": h_cap,
        },
        "hiddenEdges": hidden_edges,
    }


def test_filter_graph_empty_inputs(asset_runner):
    run = asset_runner("static/app.js")
    result = run("filterGraph", [[], [], "a"])
    assert result == {"hiddenNodes": {}, "hiddenEdges": []}