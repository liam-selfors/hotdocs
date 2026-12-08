# hotdocs-criterion: sha256:61e92059729d14e8a68c16378a2e12d434ddad4476fad936b82b6f2132ac4346
NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


def test_ac_lint_049_covered_targets(asset_runner):
    run = asset_runner("sql/rules.sql")
    result = run(
        "covered_targets",
        [
            {},
            {
                "nodes": nodes(),
                "edges": edges(
                    ("AC-1", "R-1", "covers"),
                    ("AC-2", "R-1", "covers"),
                    ("AC-3", "P-X", "covers"),
                    ("comp-a", "R-2", "depends_on"),
                ),
            },
        ],
    )
    assert result == [{"target_id": "P-X"}, {"target_id": "R-1"}]