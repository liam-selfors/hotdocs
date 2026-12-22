# hotdocs-criterion: sha256:7d96710ed9f266ca326cf450eb4a26940699a0c8a97a99b896b8eff41ca41f93
import re

import pytest

import graph_query_engine


CASES = [
    ("SELECT 'abc;\n", "line 1"),
    ("-- name: q\nSELECT 1;\n/* never closed;\n", "line 3"),
    ("\n\n-- name: q\nSELECT \"x;\n", "line 4"),
    ("-- name: q\nSELECT 1;\n\nDROP TABLE t;\n", "line 4"),
    ("-- name: q\n/* c */ INSERT INTO t VALUES (1);\n", "line 2"),
    ("-- name: Bad\nSELECT 1;\n", "line 2"),
    ("-- name: q\nSELECT 1;\n-- x\nSELECT 2\n", "line 4"),
    ("SELECT 1;\n", "line 1"),
]


@pytest.mark.parametrize("text, expected_line", CASES)
def test_split_sql_raises_value_error_with_line(text, expected_line):
    with pytest.raises(ValueError) as excinfo:
        graph_query_engine.split_sql(text)
    message = str(excinfo.value)
    assert expected_line in message, (text, message)
    # The line number must be exactly this one, not a longer number sharing its prefix.
    assert re.search(re.escape(expected_line) + r"(?!\d)", message), (text, message)


@pytest.mark.parametrize("text", ["", "-- only\n/* c */\n"])
def test_split_sql_empty_or_comment_only_returns_empty_list(text):
    result = graph_query_engine.split_sql(text)
    assert result == []
    assert isinstance(result, list)