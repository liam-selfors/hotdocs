# hotdocs-criterion: sha256:289f02f8fdf61170fde09e9de8eb5e4cd48c69b23773a7ff460651e400099d8b
import spec_linter  # noqa: F401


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
    tables = {
        "nodes": nodes(
            ("G-BAR-001", None, None, "guarantee", "comp-bar"),
            ("G-BAZ-001", None, None, "guarantee", "comp-baz"),
            ("comp-bar", "Bar", "draft", "component", None),
        ),
        "edges": edges(
            ("comp-foo", "comp-bar", "depends_on"),
            ("comp-qux", "comp-baz", "depends_on"),
            ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
            ("comp-foo", "G-BAZ-001", "depends_on_guarantees"),
            ("comp-foo", "G-NONE-001", "depends_on_guarantees"),
            ("comp-foo", "G-NONE-001", "depends_on_guarantees"),
            ("comp-foo", "comp-baz", "realizes"),
        ),
    }

    result = run("guarantee_references", [{}, tables])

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