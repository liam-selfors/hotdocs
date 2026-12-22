# hotdocs-criterion: sha256:0256beb0a18cf9fdc0366404c5eabd67e361807950eeb9e26bad2ca71bc3d138
"""AC-LINT-045: sql/rules.sql's dependency_cycles query (R-LINT-020)."""

import spec_linter  # noqa: F401  (the component under test)


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_dependency_cycles_returns_every_pair_on_the_cycle(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("dependency_cycles", [{}, {
        "nodes": nodes(),
        "edges": edges(
            ("a", "b", "depends_on"),
            ("b", "c", "depends_on"),
            ("c", "a", "depends_on"),
            ("d", "a", "depends_on"),
            ("w", "d", "depends_on"),
            ("e", "f", "realizes"),
            ("f", "e", "realizes"),
        ),
    }])
    expected = [
        {"s": "a", "t": "a"},
        {"s": "a", "t": "b"},
        {"s": "a", "t": "c"},
        {"s": "b", "t": "a"},
        {"s": "b", "t": "b"},
        {"s": "b", "t": "c"},
        {"s": "c", "t": "a"},
        {"s": "c", "t": "b"},
        {"s": "c", "t": "c"},
    ]
    assert result == expected


def test_dependency_cycles_returns_nothing_for_an_acyclic_chain(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("dependency_cycles", [{}, {
        "nodes": nodes(),
        "edges": edges(
            ("a", "b", "depends_on"),
            ("b", "c", "depends_on"),
        ),
    }])
    assert result == []