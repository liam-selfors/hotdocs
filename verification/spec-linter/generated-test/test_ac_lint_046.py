# hotdocs-criterion: sha256:f93174385b6a2bd814c4ebe75c1ef31b9a92453b9b784e30af51163894e883ea
"""AC-LINT-046: guarantee_references resolves each depends_on_guarantees edge.

Covers: R-LINT-020
"""

NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_046_guarantee_references(asset_runner):
    run = asset_runner("sql/rules.sql")

    node_table = nodes(
        ("G-BAR-001", None, None, "guarantee", "comp-bar"),
        ("G-BAZ-001", None, None, "guarantee", "comp-baz"),
        ("comp-bar", "Bar", "draft", "component", None),
    )
    edge_table = edges(
        ("comp-foo", "comp-bar", "depends_on"),
        ("comp-qux", "comp-baz", "depends_on"),
        ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
        ("comp-foo", "G-BAZ-001", "depends_on_guarantees"),
        ("comp-foo", "G-NONE-001", "depends_on_guarantees"),
        ("comp-foo", "G-NONE-001", "depends_on_guarantees"),
        ("comp-foo", "comp-baz", "realizes"),
    )

    result = run("guarantee_references", [{}, {"nodes": node_table, "edges": edge_table}])

    assert result == [
        {"source_id": "comp-foo", "target_id": "G-BAR-001",
         "guarantee_id": "G-BAR-001", "owner_component_id": "comp-bar",
         "listed": True},
        {"source_id": "comp-foo", "target_id": "G-BAZ-001",
         "guarantee_id": "G-BAZ-001", "owner_component_id": "comp-baz",
         "listed": False},
        {"source_id": "comp-foo", "target_id": "G-NONE-001",
         "guarantee_id": None, "owner_component_id": None,
         "listed": False},
    ]