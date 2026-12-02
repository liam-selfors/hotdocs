# hotdocs-criterion: sha256:f1b8d5fa884c2efdb7b9ec2882c26d91b42fd0c9ade79f8e06194ba07ec0bc7d
import re

import pytest

import graph_query_engine


ERROR_CASES = [
    ("SELECT 'abc;\n", 1),
    ("-- name: q\nSELECT 1;\n/* never closed;\n", 3),
    ("\n\n-- name: q\nSELECT \"x;\n", 4),
    ("-- name: q\nSELECT 1;\n\nDROP TABLE t;\n", 4),
    ("-- name: q\n/* c */ INSERT INTO t VALUES (1);\n", 2),
    ("-- name: Bad\nSELECT 1;\n", 2),
    ("-- name: q\nSELECT 1;\n-- x\nSELECT 2\n", 4),
    ("SELECT 1;\n", 1),
]


@pytest.mark.parametrize("text,line", ERROR_CASES)
def test_split_sql_raises_value_error_with_line(text, line):
    pattern = "line " + str(line) + r"(?!\d)"
    with pytest.raises(ValueError) as excinfo:
        graph_query_engine.split_sql(text)
    message = str(excinfo.value)
    assert re.search(pattern, message), (
        "expected message to contain " + repr("line " + str(line))
        + ", got " + repr(message)
    )


@pytest.mark.parametrize("text", ["", "-- only\n/* c */\n"])
def test_split_sql_empty_or_comment_only_returns_empty_list(text):
    assert graph_query_engine.split_sql(text) == []