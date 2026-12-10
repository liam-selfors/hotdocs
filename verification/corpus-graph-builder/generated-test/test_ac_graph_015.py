# hotdocs-criterion: sha256:9b60eab487ae3169c1fab56196ca9c1cd663f322f21b73475286d6c012dc0df6
import copy

import pytest

import corpus_graph_builder  # noqa: F401  (module under test, per the test spec)


G = {
    "nodes": {},
    "edges": [],
    "aggregates": {
        "orphan_capability_rate": 0,
        "orphan_component_rate": 0.5,
        "orphan_var_rate": 1,
    },
}

C = {
    "type": "component",
    "verification": None,
    "provenance": None,
    "size_status": "unknown",
    "sealed": False,
    "pinned_overrides": [],
    "owners": ["pipeline-team"],
    "documents": {"component.md": "# A\n"},
}

RATES = ["orphan_capability_rate", "orphan_component_rate", "orphan_var_rate"]


def g_with(key, value):
    instance = copy.deepcopy(G)
    instance[key] = copy.deepcopy(value)
    return instance


def all_rates(value):
    return {name: value for name in RATES}


CASES = [
    (
        "valid_nodes",
        g_with(
            "nodes",
            {
                "P-X": {"type": "capability"},
                "VAR-Y": {"type": "var"},
                "comp-a": C,
            },
        ),
        [],
    ),
    (
        "decision_node",
        g_with("nodes", {"P-X": {"type": "decision"}}),
        ["/nodes/P-X: matches no option"],
    ),
    (
        "empty_aggregates",
        g_with("aggregates", {}),
        [
            "/aggregates: missing orphan_capability_rate",
            "/aggregates: missing orphan_component_rate",
            "/aggregates: missing orphan_var_rate",
        ],
    ),
    (
        "null_rates",
        g_with("aggregates", all_rates(None)),
        [
            "/aggregates/orphan_capability_rate: expected number",
            "/aggregates/orphan_component_rate: expected number",
            "/aggregates/orphan_var_rate: expected number",
        ],
    ),
    (
        "negative_rates",
        g_with("aggregates", all_rates(-0.5)),
        [
            "/aggregates/orphan_capability_rate: below 0",
            "/aggregates/orphan_component_rate: below 0",
            "/aggregates/orphan_var_rate: below 0",
        ],
    ),
    (
        "rates_above_one",
        g_with("aggregates", all_rates(1.5)),
        [
            "/aggregates/orphan_capability_rate: above 1",
            "/aggregates/orphan_component_rate: above 1",
            "/aggregates/orphan_var_rate: above 1",
        ],
    ),
    (
        "extra_aggregate",
        g_with(
            "aggregates",
            {
                "orphan_capability_rate": 0,
                "orphan_component_rate": 0.5,
                "orphan_var_rate": 1,
                "extra": 0,
            },
        ),
        ["/aggregates: unexpected extra"],
    ),
]


def test_ac_graph_015_g_itself_is_valid(asset_runner):
    run = asset_runner("schemas/graph.schema.json")
    assert run("validate", [copy.deepcopy(G)]) == []


@pytest.mark.parametrize(
    "instance, expected",
    [(case[1], case[2]) for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_ac_graph_015(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected