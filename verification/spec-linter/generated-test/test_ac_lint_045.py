# hotdocs-criterion: sha256:7e9e200a2f7057440a7462ed33a0b4d1e92051d36017af829e8eb8d45ca23ecf
"""AC-LINT-045: the dependency_cycles named query of sql/rules.sql (R-LINT-020)."""

import spec_linter  # noqa: F401  (module under test; the query runs via asset_runner)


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
    tables = {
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
    }
    result = run("dependency_cycles", [{}, tables])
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
    tables = {
        "nodes": nodes(),
        "edges": edges(
            ("a", "b", "depends_on"),
            ("b", "c", "depends_on"),
        ),
    }
    result = run("dependency_cycles", [{}, tables])
    assert result == []