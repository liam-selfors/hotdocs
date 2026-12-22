# hotdocs-criterion: sha256:3db203ee0cbe5f38eb857396827061503ea2184f86c8070e6b682678dd385ec0
"""AC-LINT-044: the deprecated_status and reference_edges named queries of
sql/rules.sql return exactly the rows R-LINT-020's SQL defines."""

import spec_linter  # noqa: F401  (the component under test)


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def _tables():
    return {
        "nodes": nodes(
            ("A", None, "deprecated", "decision", None),
            ("A", None, "draft", "decision", None),
            ("B", None, "draft", "component", None),
            ("C", None, None, "requirement", "comp-x"),
        ),
        "edges": edges(
            ("comp-b", "comp-a", "depends_on"),
            ("comp-b", "comp-a", "depends_on"),
            ("comp-a", "P-X", "realizes"),
            ("comp-a", "VAR-X", "uses_var"),
            ("AC-A-001", "R-A-001", "covers"),
            ("comp-a", "G-B-001", "depends_on_guarantees"),
        ),
    }


def test_deprecated_status(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("deprecated_status", [{}, _tables()])
    assert result == [
        {"id": "A", "deprecated": True},
        {"id": "B", "deprecated": False},
        {"id": "C", "deprecated": False},
    ]


def test_reference_edges(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("reference_edges", [{}, _tables()])
    assert result == [
        {"source_id": "comp-a", "edge_type": "realizes", "target_id": "P-X"},
        {"source_id": "comp-a", "edge_type": "uses_var", "target_id": "VAR-X"},
        {"source_id": "comp-b", "edge_type": "depends_on", "target_id": "comp-a"},
    ]