# hotdocs-criterion: sha256:a3b061b37ea537cc5912f556e1c0ff170666ba9e33c90d556e630c08f09dc259
import re

import pytest

import graph_query_engine


CASES = [
    ("SELECT 'abc;\n", 1),
    ("-- name: q\nSELECT 1;\n/* never closed;\n", 3),
    ("\n\n-- name: q\nSELECT \"x;\n", 4),
    ("-- name: q\nSELECT 1;\n\nDROP TABLE t;\n", 4),
    ("-- name: q\n/* c */ INSERT INTO t VALUES (1);\n", 2),
    ("-- name: Bad\nSELECT 1;\n", 2),
    ("-- name: q\nSELECT 1;\n-- x\nSELECT 2\n", 4),
    ("SELECT 1;\n", 1),
]


@pytest.mark.parametrize("text,line", CASES)
def test_split_sql_raises_value_error_naming_line(text, line):
    with pytest.raises(ValueError) as excinfo:
        graph_query_engine.split_sql(text)
    message = str(excinfo.value)
    assert re.search(r"line " + str(line) + r"(?![0-9])", message), (
        "expected 'line " + str(line) + "' in message " + repr(message)
        + " for text " + repr(text)
    )


@pytest.mark.parametrize("text", ["", "-- only\n/* c */\n"])
def test_split_sql_empty_or_comment_only_returns_empty_list(text):
    result = graph_query_engine.split_sql(text)
    assert result == []