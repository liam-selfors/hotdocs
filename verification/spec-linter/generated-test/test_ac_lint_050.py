# hotdocs-criterion: sha256:fedcb2b804ad87b7a3c2d7531777ce6ae9b9a72d0b3ad13d8abd3e4a9cbb26c8
import pytest

import spec_linter


NODE_COLUMNS = ["id", "title", "status", "kind", "owner_component_id"]
EDGE_COLUMNS = ["source_id", "target_id", "edge_type"]


def nodes(*rows):
    return {"columns": {c: "VARCHAR" for c in NODE_COLUMNS},
            "rows": [dict(zip(NODE_COLUMNS, r)) for r in rows]}


def edges(*rows):
    return {"columns": {c: "VARCHAR" for c in EDGE_COLUMNS},
            "rows": [dict(zip(EDGE_COLUMNS, r)) for r in rows]}


QUERY_NAMES = [
    "deprecated_status",
    "reference_edges",
    "dependency_cycles",
    "uncovered_requirements",
    "dangling_covers",
    "guarantee_references",
    "covered_targets",
]


@pytest.mark.parametrize("name", QUERY_NAMES)
def test_each_named_query_returns_empty_on_empty_tables(asset_runner, name):
    run = asset_runner("sql/rules.sql")
    result = run(name, [{}, {"nodes": nodes(), "edges": edges()}])
    assert result == []


def test_all_seven_queries_return_empty_on_empty_tables(asset_runner):
    run = asset_runner("sql/rules.sql")
    results = {
        name: run(name, [{}, {"nodes": nodes(), "edges": edges()}])
        for name in QUERY_NAMES
    }
    assert results == {name: [] for name in QUERY_NAMES}


def test_unknown_query_name_raises(asset_runner):
    run = asset_runner("sql/rules.sql")
    with pytest.raises(Exception, match="no entry no_such_query"):
        run("no_such_query", [{}, {"nodes": nodes(), "edges": edges()}])