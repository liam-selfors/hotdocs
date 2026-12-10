# hotdocs-criterion: sha256:fdd3321002234b50c0fe2e67270c188b20a2f9207c6bf61d03f3bb7aa7ed3e74
"""AC-GRAPH-016: schemas/graph.schema.json's component_node and other_node
definitions accept and reject exactly the instances the criterion lists
(R-GRAPH-011)."""

import copy

import pytest

import corpus_graph_builder  # noqa: F401  (the module under test)


ASSET = "schemas/graph.schema.json"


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
    c = _component()
    for key, value in changes.items():
        c[key] = value
    return c


def _all_none():
    c = _component()
    return {key: None for key in c}


def _with_extra():
    c = _component()
    c["extra"] = 1
    return c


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
        _all_none(),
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
    ("extra_key", _with_extra(), ["/: unexpected extra"]),
]


OTHER_CASES = [
    ("valid_var", {"type": "var"}, []),
    ("none", None, ["/: expected object"]),
    ("empty", {}, ["/: missing type"]),
    ("type_none", {"type": None}, ["/type: expected string"]),
    ("type_decision", {"type": "decision"}, ['/type: not allowed: "decision"']),
    ("extra_key", {"type": "var", "x": 1}, ["/: unexpected x"]),
]


@pytest.mark.parametrize(
    "instance, expected",
    [(inst, exp) for _, inst, exp in COMPONENT_CASES],
    ids=[name for name, _, _ in COMPONENT_CASES],
)
def test_component_node_validation(asset_runner, instance, expected):
    run = asset_runner(ASSET)
    result = run("validate", [copy.deepcopy(instance), "component_node"])
    assert list(result) == expected


@pytest.mark.parametrize(
    "instance, expected",
    [(inst, exp) for _, inst, exp in OTHER_CASES],
    ids=[name for name, _, _ in OTHER_CASES],
)
def test_other_node_validation(asset_runner, instance, expected):
    run = asset_runner(ASSET)
    result = run("validate", [copy.deepcopy(instance), "other_node"])
    assert list(result) == expected