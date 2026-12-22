# hotdocs-criterion: sha256:15bff7987edb43bcb057b3a31943e26ea251aaa665d58298d428d49b0511e7b5
"""AC-GQE-016: split_sql splits testing.md's SPLIT_TEXT into exactly three statements.

Covers: R-GQE-010
"""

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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_gqe_016_split_sql_returns_exact_statements():
    result = graph_query_engine.split_sql(SPLIT_TEXT)

    result = list(result)
    assert len(result) == len(EXPECTED), result

    normalized = [
        {
            "form": field(item, "form"),
            "name": field(item, "name"),
            "sql": field(item, "sql"),
        }
        for item in result
    ]
    assert normalized == EXPECTED

    for item, expected in zip(result, EXPECTED):
        if isinstance(item, dict):
            assert item == expected