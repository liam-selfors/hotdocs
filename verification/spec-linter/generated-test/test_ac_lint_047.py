# hotdocs-criterion: sha256:6a9d97c9be8775fa7fafdec4b566a8d227c163b69da66f8a8cea7951a59dba69
"""AC-LINT-047: uncovered_requirements returns each requirement node that is
the target of no covers edge, de-duplicated and ordered by owner then id."""

import spec_linter  # noqa: F401  (module under test; the query runs via its asset)


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_047_uncovered_requirements(asset_runner):
    run = asset_runner("sql/rules.sql")

    node_table = nodes(
        ("R-A-001", None, None, "requirement", "comp-a"),
        ("R-A-002", None, None, "requirement", "comp-a"),
        ("R-A-002", None, None, "requirement", "comp-a"),
        ("R-B-001", None, None, "requirement", "comp-b"),
        ("AC-A-001", None, None, "acceptance", "comp-a"),
        ("comp-a", "A", "draft", "component", None),
    )
    edge_table = edges(
        ("AC-A-001", "R-A-001", "covers"),
        ("comp-a", "R-A-002", "depends_on"),
    )

    result = run("uncovered_requirements",
                 [{}, {"nodes": node_table, "edges": edge_table}])

    assert result == [
        {"id": "R-A-002", "owner_component_id": "comp-a"},
        {"id": "R-B-001", "owner_component_id": "comp-b"},
    ]