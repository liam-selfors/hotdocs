# hotdocs-criterion: sha256:bc4ebd0c662b117c1b48e9a036295b330c19b7f18141ed7c942d56bee3f78dc6
"""AC-GRAPH-016: schemas/graph.schema.json's component_node and other_node
definitions accept exactly the shapes CorpusGraph gives (R-GRAPH-011)."""

import copy

import pytest

import corpus_graph_builder  # noqa: F401  (module under test)


def _component():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {"component.md": "# A\n"},
    }


def _with(**changes):
    node = copy.deepcopy(_component())
    node.update(changes)
    return node


def _every_value_none():
    node = _component()
    return {key: None for key in node}


COMPONENT_CASES = [
    ("valid", _component(), []),
    ("none", None, ["/: expected object"]),
    (
        "empty",
        {},
        [
            "/: missing type",
            "/: missing verification",
            "/: missing provenance",
            "/: missing size_status",
            "/: missing sealed",
            "/: missing pinned_overrides",
            "/: missing owners",
            "/: missing documents",
        ],
    ),
    (
        "every_value_none",
        _every_value_none(),
        [
            "/type: expected string",
            "/size_status: expected string",
            "/sealed: expected boolean",
            "/pinned_overrides: expected array",
            "/owners: expected array",
            "/documents: expected object",
        ],
    ),
    (
        "type_capability",
        _with(type="capability"),
        ['/type: not allowed: "capability"'],
    ),
    (
        "size_status_huge",
        _with(size_status="huge"),
        ['/size_status: not allowed: "huge"'],
    ),
    (
        "owners_none_item",
        _with(owners=[None]),
        ["/owners/0: expected string"],
    ),
    (
        "documents_none_value",
        _with(documents={"component.md": None}),
        ["/documents/component.md: expected string"],
    ),
    (
        "extra_key",
        _with(extra=1),
        ["/: unexpected extra"],
    ),
]


OTHER_CASES = [
    ("valid", {"type": "var"}, []),
    ("none", None, ["/: expected object"]),
    ("empty", {}, ["/: missing type"]),
    ("type_none", {"type": None}, ["/type: expected string"]),
    ("type_decision", {"type": "decision"}, ['/type: not allowed: "decision"']),
    ("extra_key", {"type": "var", "x": 1}, ["/: unexpected x"]),
]


@pytest.mark.parametrize(
    "instance,expected",
    [(inst, exp) for _, inst, exp in COMPONENT_CASES],
    ids=[name for name, _, _ in COMPONENT_CASES],
)
def test_component_node_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [copy.deepcopy(instance), "component_node"])
    assert result == expected


@pytest.mark.parametrize(
    "instance,expected",
    [(inst, exp) for _, inst, exp in OTHER_CASES],
    ids=[name for name, _, _ in OTHER_CASES],
)
def test_other_node_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [copy.deepcopy(instance), "other_node"])
    assert result == expected