# hotdocs-criterion: sha256:d5407bff32d2a435bba677100feec886ab2c9b713448356f492d2160dabab28a
"""AC-LINT-049: covered_targets returns each distinct covers target, sorted."""

NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_049_covered_targets_distinct_sorted(asset_runner):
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