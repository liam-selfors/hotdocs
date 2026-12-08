# hotdocs-criterion: sha256:3cd37084bb8365b199f1581c6c78c527cb452ee9f0145245373dfa32c314a2b4
import shutil

import pytest

import kind_sql


T_SQL = (
    "-- name: kinds\n"
    "SELECT typeof(s) AS s, typeof(b) AS b, typeof(i) AS i, typeof(f) AS f,\n"
    "  typeof(j) AS j, typeof(n) AS n FROM t;\n"
    "-- name: typed\n"
    "SELECT d + 1 AS next_day, price * 2 AS twice, tags, meta, flag FROM things;\n"
    "-- name: none\n"
    "SELECT count(*) AS n FROM empty;\n"
)


def _write_t_sql(tmp_path):
    path = tmp_path / "t.sql"
    path.write_text(T_SQL, encoding="utf-8", newline="")
    return path


def _runner(tmp_path):
    assert shutil.which("duckdb") is not None, "duckdb must be on PATH"
    return kind_sql.asset_runner(_write_t_sql(tmp_path))


def test_kinds_infers_column_types(tmp_path):
    run = _runner(tmp_path)
    result = run(
        "kinds",
        [
            {},
            {
                "t": [
                    {"s": "x", "b": True, "i": 1, "f": 1.5, "j": [1], "n": None},
                    {"s": None, "b": False, "i": 2, "f": 2.5, "j": {"a": 1}, "n": None},
                ]
            },
        ],
    )
    expected_row = {
        "s": "VARCHAR",
        "b": "BOOLEAN",
        "i": "BIGINT",
        "f": "DOUBLE",
        "j": "JSON",
        "n": "VARCHAR",
    }
    assert result == [expected_row, expected_row]


def test_typed_columns_render_as_duckdb_does(tmp_path):
    run = _runner(tmp_path)
    result = run(
        "typed",
        [
            {},
            {
                "things": {
                    "columns": {
                        "d": "DATE",
                        "price": "DECIMAL(6,2)",
                        "tags": "VARCHAR[]",
                        "meta": "JSON",
                        "flag": "BOOLEAN",
                    },
                    "rows": [
                        {
                            "d": "2024-02-28",
                            "price": "1.25",
                            "tags": ["x"],
                            "meta": {"k": [1]},
                            "flag": True,
                        }
                    ],
                }
            },
        ],
    )
    assert result == [
        {
            "next_day": "2024-02-29",
            "twice": "2.50",
            "tags": ["x"],
            "meta": {"k": [1]},
            "flag": True,
        }
    ]


def test_empty_table_with_columns(tmp_path):
    run = _runner(tmp_path)
    result = run("none", [{}, {"empty": {"columns": {"a": "BIGINT"}, "rows": []}}])
    assert result == [{"n": 0}]


@pytest.mark.parametrize(
    "tables, message",
    [
        ({"t": [{"s": 1}, {"s": "x"}]}, "mixed types in t.s"),
        ({"t": [{"i": 1}, {"i": 1.5}]}, "mixed types in t.i"),
        ({"t": []}, "no rows for t; give columns"),
        ({"t": [{"a": 1}, {"b": 1}]}, "rows of t differ in keys"),
    ],
)
def test_bad_tables_raise_asset_error(tmp_path, tables, message):
    run = _runner(tmp_path)
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("kinds", [{}, tables])
    assert str(excinfo.value) == message