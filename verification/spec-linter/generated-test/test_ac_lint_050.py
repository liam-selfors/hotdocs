# hotdocs-criterion: sha256:a69dc92a2abc5147ae9cf6051d438ce465ae0c4565d1ffcf492a243652a76be3
import pytest

import spec_linter  # noqa: F401  (the component under test owns sql/rules.sql)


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
def test_named_query_on_empty_graph_returns_no_rows(asset_runner, name):
    run = asset_runner("sql/rules.sql")
    result = run(name, [{}, {"nodes": nodes(), "edges": edges()}])
    assert result == []


def test_all_seven_named_queries_return_empty_lists(asset_runner):
    run = asset_runner("sql/rules.sql")
    results = {
        name: run(name, [{}, {"nodes": nodes(), "edges": edges()}])
        for name in QUERY_NAMES
    }
    assert results == {name: [] for name in QUERY_NAMES}


def test_unknown_query_name_raises_no_entry(asset_runner):
    run = asset_runner("sql/rules.sql")
    with pytest.raises(Exception, match="no entry no_such_query"):
        run("no_such_query", [{}, {"nodes": nodes(), "edges": edges()}])