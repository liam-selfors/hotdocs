# hotdocs-criterion: sha256:e38d2a0c891dda0962c2eddfe96f3b9bee2024df775b795c0700146ab97654e1
"""AC-LINT-048: dangling_covers reports each covers edge whose target is
no requirement or capability node, with its source's owner when the
source is an acceptance or capability_scenario node (R-LINT-021)."""

import spec_linter  # noqa: F401  (module under test)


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
            ("AC-A-001", None, None, "acceptance", "comp-a"),
            ("AC-A-002", None, None, "acceptance", "comp-a"),
            ("CS-X-001", None, None, "capability_scenario", None),
            ("R-A-001", None, None, "requirement", "comp-a"),
            ("P-X", "X", "draft", "capability", None),
            ("comp-a", "A", "draft", "component", None),
        ),
        "edges": edges(
            ("AC-A-001", "R-A-001", "covers"),
            ("AC-A-002", "R-NOPE", "covers"),
            ("AC-A-002", "R-NOPE", "covers"),
            ("CS-X-001", "P-NOPE", "covers"),
            ("CS-X-001", "P-X", "covers"),
            ("AC-GONE-001", "comp-a", "covers"),
            ("comp-a", "R-MISSING", "depends_on"),
        ),
    }


def test_ac_lint_048_dangling_covers(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("dangling_covers", [{}, _tables()])
    assert result == [
        {"source_id": "AC-A-002", "target_id": "R-NOPE",
         "owner_component_id": "comp-a"},
        {"source_id": "AC-GONE-001", "target_id": "comp-a",
         "owner_component_id": None},
        {"source_id": "CS-X-001", "target_id": "P-NOPE",
         "owner_component_id": None},
    ]