# hotdocs-criterion: sha256:d9901d1ed7053fb481c1231228ac151e74748544456edb2b205d875841ffd7a1
import copy

import pytest

import corpus_graph_builder  # noqa: F401  (module under test, imported as required)


G = {
    "nodes": {},
    "edges": [],
    "aggregates": {
        "orphan_capability_rate": 0,
        "orphan_component_rate": 0.5,
        "orphan_var_rate": 1,
    },
}


def g_with(key, value):
    instance = copy.deepcopy(G)
    instance[key] = value
    return instance


CASES = [
    ("G", copy.deepcopy(G), []),
    (
        "G with valid edges",
        g_with(
            "edges",
            [
                {"from": "comp-a", "to": "comp-b", "kind": "depends_on"},
                {"from": "comp-a", "to": "P-X", "kind": "realizes"},
                {"from": "comp-a", "to": "VAR-Y", "kind": "uses_var"},
            ],
        ),
        [],
    ),
    ("None", None, ["/: expected object"]),
    (
        "empty object",
        {},
        ["/: missing nodes", "/: missing edges", "/: missing aggregates"],
    ),
    (
        "all None",
        {"nodes": None, "edges": None, "aggregates": None},
        [
            "/nodes: expected object",
            "/edges: expected array",
            "/aggregates: expected object",
        ],
    ),
    ("G with extra", g_with("extra", 1), ["/: unexpected extra"]),
    ("edge None", g_with("edges", [None]), ["/edges/0: expected object"]),
    (
        "edge empty",
        g_with("edges", [{}]),
        [
            "/edges/0: missing from",
            "/edges/0: missing to",
            "/edges/0: missing kind",
        ],
    ),
    (
        "edge fields None",
        g_with("edges", [{"from": None, "to": None, "kind": None}]),
        [
            "/edges/0/from: expected string",
            "/edges/0/to: expected string",
            "/edges/0/kind: expected string",
        ],
    ),
    (
        "edge kind not allowed",
        g_with("edges", [{"from": "a", "to": "b", "kind": "owns"}]),
        ['/edges/0/kind: not allowed: "owns"'],
    ),
    (
        "edge extra key",
        g_with("edges", [{"from": "a", "to": "b", "kind": "realizes", "note": 1}]),
        ["/edges/0: unexpected note"],
    ),
]


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_graph_014_graph_schema_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected