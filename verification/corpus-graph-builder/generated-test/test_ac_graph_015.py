# hotdocs-criterion: sha256:10685189c989d8d03349959784b87ac46c9575aa70c38acef73e5a5f5328cf81
import copy

import pytest

import corpus_graph_builder  # noqa: F401  (component under test; schema read via asset_runner)


RATES = ("orphan_capability_rate", "orphan_component_rate", "orphan_var_rate")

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


def g_with(key, value):
    instance = copy.deepcopy(G)
    instance[key] = copy.deepcopy(value)
    return instance


@pytest.fixture
def run(asset_runner):
    return asset_runner("schemas/graph.schema.json")


def test_valid_nodes_of_each_type(run):
    instance = g_with(
        "nodes",
        {
            "P-X": {"type": "capability"},
            "VAR-Y": {"type": "var"},
            "comp-a": C,
        },
    )
    assert run("validate", [instance]) == []


def test_node_of_other_type_matches_no_option(run):
    instance = g_with("nodes", {"P-X": {"type": "decision"}})
    assert run("validate", [instance]) == ["/nodes/P-X: matches no option"]


def test_empty_aggregates_reports_missing_rates_in_order(run):
    instance = g_with("aggregates", {})
    assert run("validate", [instance]) == [
        "/aggregates: missing orphan_capability_rate",
        "/aggregates: missing orphan_component_rate",
        "/aggregates: missing orphan_var_rate",
    ]


def test_null_rates_expected_number(run):
    instance = g_with("aggregates", {name: None for name in RATES})
    assert run("validate", [instance]) == [
        "/aggregates/orphan_capability_rate: expected number",
        "/aggregates/orphan_component_rate: expected number",
        "/aggregates/orphan_var_rate: expected number",
    ]


def test_negative_rates_below_zero(run):
    instance = g_with("aggregates", {name: -0.5 for name in RATES})
    assert run("validate", [instance]) == [
        "/aggregates/orphan_capability_rate: below 0",
        "/aggregates/orphan_component_rate: below 0",
        "/aggregates/orphan_var_rate: below 0",
    ]


def test_rates_above_one(run):
    instance = g_with("aggregates", {name: 1.5 for name in RATES})
    assert run("validate", [instance]) == [
        "/aggregates/orphan_capability_rate: above 1",
        "/aggregates/orphan_component_rate: above 1",
        "/aggregates/orphan_var_rate: above 1",
    ]


def test_extra_aggregate_key_unexpected(run):
    aggregates = dict(G["aggregates"])
    aggregates["extra"] = 0
    instance = g_with("aggregates", aggregates)
    assert run("validate", [instance]) == ["/aggregates: unexpected extra"]


def test_base_graph_is_valid(run):
    assert run("validate", [copy.deepcopy(G)]) == []