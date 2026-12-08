# hotdocs-criterion: sha256:d31b6934f47d092e4b3fa12fa64888ffc47a06b30b96620c353f1497875f27d3
import spec_linter  # noqa: F401


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_048_dangling_covers(asset_runner):
    run = asset_runner("sql/rules.sql")
    node_table = nodes(
        ("AC-A-001", None, None, "acceptance", "comp-a"),
        ("AC-A-002", None, None, "acceptance", "comp-a"),
        ("CS-X-001", None, None, "capability_scenario", None),
        ("R-A-001", None, None, "requirement", "comp-a"),
        ("P-X", "X", "draft", "capability", None),
        ("comp-a", "A", "draft", "component", None),
    )
    edge_table = edges(
        ("AC-A-001", "R-A-001", "covers"),
        ("AC-A-002", "R-NOPE", "covers"),
        ("AC-A-002", "R-NOPE", "covers"),
        ("CS-X-001", "P-NOPE", "covers"),
        ("CS-X-001", "P-X", "covers"),
        ("AC-GONE-001", "comp-a", "covers"),
        ("comp-a", "R-MISSING", "depends_on"),
    )

    result = run("dangling_covers", [{}, {"nodes": node_table, "edges": edge_table}])

    assert result == [
        {"source_id": "AC-A-002", "target_id": "R-NOPE", "owner_component_id": "comp-a"},
        {"source_id": "AC-GONE-001", "target_id": "comp-a", "owner_component_id": None},
        {"source_id": "CS-X-001", "target_id": "P-NOPE", "owner_component_id": None},
    ]