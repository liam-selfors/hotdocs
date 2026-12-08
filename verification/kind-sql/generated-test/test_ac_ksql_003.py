# hotdocs-criterion: sha256:f962b04411dd134bba8ec1caebce27557e423aaa1651b52cb24c8f8d026f84c6
import kind_sql


MULTI_SQL = (
    "CREATE OR REPLACE VIEW a AS SELECT 1 AS x;\n"
    "CREATE TABLE t (x INT);\n"
    "-- name: a\n"
    "SELECT 2;\n"
    "SELECT 3;\n"
    "CREATE OR REPLACE VIEW b AS SELECT a,, b FROM t;\n"
    "-- name: c\n"
    "SELECT 'HTTPS://x' AS u, 's3://b/k' AS v, \"http://not\" AS w;\n"
    "SELECT 4\n"
)


def test_ac_ksql_003_layout_errors_order_and_messages(tmp_path):
    path = tmp_path / "multi.sql"
    path.write_text(MULTI_SQL, encoding="utf-8", newline="")

    assert path.read_text(encoding="utf-8").count("\n") == 9

    result = kind_sql.layout_errors(path)

    assert result == [
        "parse error: line 9: text after the last ;",
        "line 2: unexpected statement",
        "line 4: duplicate name a",
        "line 5: unexpected statement",
        "line 6: parse error: syntax error at or near \",\"",
        "forbidden: HTTPS://",
        "forbidden: s3://",
    ]