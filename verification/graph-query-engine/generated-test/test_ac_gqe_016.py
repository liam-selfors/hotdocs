# hotdocs-criterion: sha256:92a5cd2860cbfdbc8f9ad7f77cbf5a77c93355a76555e56741b4ffe527c7adf1
import graph_query_engine


SPLIT_TEXT = (
    "/* header; not a statement */\n"
    "-- name: first\n"
    "SELECT 'a;b' AS \"x;y\", 'it''s;' AS q; -- trailing; comment\n"
    "create or replace view v_1 AS SELECT 1 AS n;\n"
    "-- a note\n"
    "-- name: second\n"
    "WITH t AS (SELECT 2 AS m) SELECT m FROM t;\n"
    "/* end */ -- done\n"
)


EXPECTED = [
    {
        "form": "query",
        "name": "first",
        "sql": "/* header; not a statement */\n-- name: first\nSELECT 'a;b' AS \"x;y\", 'it''s;' AS q;",
    },
    {
        "form": "view",
        "name": "v_1",
        "sql": " -- trailing; comment\ncreate or replace view v_1 AS SELECT 1 AS n;",
    },
    {
        "form": "query",
        "name": "second",
        "sql": "\n-- a note\n-- name: second\nWITH t AS (SELECT 2 AS m) SELECT m FROM t;",
    },
]


def test_ac_gqe_016_split_sql_returns_exact_statements():
    result = graph_query_engine.split_sql(SPLIT_TEXT)

    assert isinstance(result, list)
    assert len(result) == len(EXPECTED)
    for got, want in zip(result, EXPECTED):
        assert isinstance(got, dict)
        assert set(got.keys()) == {"form", "name", "sql"}
        assert got["form"] == want["form"]
        assert got["name"] == want["name"]
        assert got["sql"] == want["sql"]
    assert result == EXPECTED