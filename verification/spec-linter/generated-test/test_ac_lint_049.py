# hotdocs-criterion: sha256:6ffbe7cc38b6f65f6d37005f7291439537c274a60a347ae7d421a55e3eab0793
"""AC-LINT-049: the named query covered_targets of sql/rules.sql returns the
distinct targets of covers edges, sorted, and ignores every other edge type."""

import spec_linter  # noqa: F401  (the component under test)


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_049_covered_targets_distinct_sorted_covers_only(asset_runner):
    run = asset_runner("sql/rules.sql")
    tables = {
        "nodes": nodes(),
        "edges": edges(
            ("AC-1", "R-1", "covers"),
            ("AC-2", "R-1", "covers"),
            ("AC-3", "P-X", "covers"),
            ("comp-a", "R-2", "depends_on"),
        ),
    }

    result = run("covered_targets", [{}, tables])

    assert result == [{"target_id": "P-X"}, {"target_id": "R-1"}]