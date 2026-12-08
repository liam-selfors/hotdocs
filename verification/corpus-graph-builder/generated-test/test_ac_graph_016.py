# hotdocs-criterion: sha256:54a9dbca2023cfbe3c6eb637aa8ede8fa4fe8f99a084786f9116e060215b25de
"""AC-GRAPH-016: schemas/graph.schema.json validates component_node and
other_node definitions exactly as specified (R-GRAPH-011)."""

import copy

import pytest

import corpus_graph_builder  # noqa: F401  (module under test, per test spec)


def base_component():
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


def c_with(**changes):
    c = copy.deepcopy(base_component())
    for key, value in changes.items():
        c[key] = value
    return c


def c_all_none():
    return {key: None for key in base_component()}


def c_with_extra():
    c = base_component()
    c["extra"] = 1
    return c


COMPONENT_CASES = [
    ("valid", base_component(), []),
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
        c_all_none(),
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
        c_with(type="capability"),
        ['/type: not allowed: "capability"'],
    ),
    (
        "size_status_huge",
        c_with(size_status="huge"),
        ['/size_status: not allowed: "huge"'],
    ),
    (
        "owners_none_item",
        c_with(owners=[None]),
        ["/owners/0: expected string"],
    ),
    (
        "documents_none_value",
        c_with(documents={"component.md": None}),
        ["/documents/component.md: expected string"],
    ),
    ("extra_key", c_with_extra(), ["/: unexpected extra"]),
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
    "instance,expected",
    [(inst, exp) for _, inst, exp in COMPONENT_CASES],
    ids=[name for name, _, _ in COMPONENT_CASES],
)
def test_component_node_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [copy.deepcopy(instance), "component_node"])
    assert list(result) == expected


@pytest.mark.parametrize(
    "instance,expected",
    [(inst, exp) for _, inst, exp in OTHER_CASES],
    ids=[name for name, _, _ in OTHER_CASES],
)
def test_other_node_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/graph.schema.json")
    result = run("validate", [copy.deepcopy(instance), "other_node"])
    assert list(result) == expected