# hotdocs-criterion: sha256:60f58591f03b28cae455e7b4600dc44726e155d8be4948c7cea6ff6eb5f7345c
"""AC-LINT-045: dependency_cycles returns every pair on a depends_on cycle (R-LINT-020)."""

import spec_linter  # noqa: F401  (the component under test; its SQL asset is run below)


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
        {"s": x, "t": y}
        for x in ("a", "b", "c")
        for y in ("a", "b", "c")
    ]
    assert result == expected


def test_dependency_cycles_returns_nothing_for_an_acyclic_graph(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("dependency_cycles", [{}, {
        "nodes": nodes(),
        "edges": edges(
            ("a", "b", "depends_on"),
            ("b", "c", "depends_on"),
        ),
    }])
    assert result == []