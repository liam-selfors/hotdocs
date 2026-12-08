# hotdocs-criterion: sha256:96dc5abc88cc894aebf33506f25271f497cd7c26a59fb7e209cffe94b331dd9c
import spec_linter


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


def test_dependency_cycles_returns_empty_for_acyclic_chain(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run("dependency_cycles", [{}, {
        "nodes": nodes(),
        "edges": edges(
            ("a", "b", "depends_on"),
            ("b", "c", "depends_on"),
        ),
    }])
    assert result == []