# hotdocs-criterion: sha256:fb551d2c395ed2a2427628d9a69fbe81cc085d472ec1335e979b2043016d985e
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_split_sql_returns_exact_statements():
    expected = [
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

    result = graph_query_engine.split_sql(SPLIT_TEXT)

    assert isinstance(result, list)
    assert len(result) == len(expected)
    actual = [
        {
            "form": field(item, "form"),
            "name": field(item, "name"),
            "sql": field(item, "sql"),
        }
        for item in result
    ]
    assert actual == expected
    # Each element is exactly the three-key dict described.
    for item in result:
        assert isinstance(item, dict)
        assert set(item.keys()) == {"form", "name", "sql"}
    assert result == expected