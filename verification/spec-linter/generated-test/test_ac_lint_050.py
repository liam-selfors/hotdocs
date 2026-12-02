# hotdocs-criterion: sha256:8da964a6b351e8fdb1e5522d7fd1d384eb4950a53767f67b729fe9fdd9288fe3
import pytest

import spec_linter  # noqa: F401  (module under test, per the test spec)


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
def test_named_query_on_empty_graph_returns_empty_list(asset_runner, name):
    run = asset_runner("sql/rules.sql")
    result = run(name, [{}, {"nodes": nodes(), "edges": edges()}])
    assert result == []


def test_all_named_queries_on_empty_graph_return_empty_list(asset_runner):
    run = asset_runner("sql/rules.sql")
    for name in QUERY_NAMES:
        result = run(name, [{}, {"nodes": nodes(), "edges": edges()}])
        assert result == [], name


def test_unknown_query_name_raises(asset_runner):
    run = asset_runner("sql/rules.sql")
    with pytest.raises(Exception, match="no entry no_such_query"):
        run("no_such_query", [{}, {"nodes": nodes(), "edges": edges()}])