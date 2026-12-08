# hotdocs-criterion: sha256:b74395fb22ec8b4e128965f88405f62cb71cc80619a189186ec33f144b88055e
import pytest

import kind_sql


R_SQL = (
    "CREATE OR REPLACE VIEW active AS\n"
    "SELECT id, size FROM items WHERE state = '{state}';\n"
    "CREATE OR REPLACE VIEW totals AS\n"
    "SELECT count(*) AS n, sum(size) AS total FROM active;\n"
    "-- name: by_size\n"
    "SELECT id FROM active ORDER BY size;\n"
)

ITEMS = {
    "items": [
        {"id": "b", "size": 2, "state": "on"},
        {"id": "a", "size": 5, "state": "on"},
        {"id": "c", "size": 1, "state": "off"},
    ]
}


def _write_r(tmp_path):
    path = tmp_path / "r.sql"
    path.write_text(R_SQL, encoding="utf-8", newline="")
    return path


def test_active_view_rows_sorted(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    assert run("active", [{"state": "on"}, ITEMS]) == [
        {"id": "a", "size": 5},
        {"id": "b", "size": 2},
    ]


def test_totals_sum_is_string(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    assert run("totals", [{"state": "on"}, ITEMS]) == [{"n": 2, "total": "7"}]


def test_named_query_keeps_order(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    assert run("by_size", [{"state": "on"}, ITEMS]) == [{"id": "b"}, {"id": "a"}]


def test_active_view_off(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    assert run("active", [{"state": "off"}, ITEMS]) == [{"id": "c", "size": 1}]


def test_missing_parameter_with_empty_params(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("by_size", [{}, ITEMS])
    assert str(excinfo.value) == "missing parameter state"


def test_missing_parameter_with_no_args(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("by_size", [])
    assert str(excinfo.value) == "missing parameter state"


def test_no_entry(tmp_path):
    run = kind_sql.asset_runner(_write_r(tmp_path))
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("nothing", [])
    assert str(excinfo.value) == "no entry nothing"


def test_file_read_at_each_call_invalid_layout(tmp_path):
    path = _write_r(tmp_path)
    run = kind_sql.asset_runner(path)
    path.write_text("SELECT 1;\n", encoding="utf-8", newline="")
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("active", [])
    assert str(excinfo.value) == "invalid layout: line 1: unexpected statement"


def test_all_steps_in_sequence(tmp_path):
    path = _write_r(tmp_path)
    run = kind_sql.asset_runner(path)
    assert run("active", [{"state": "on"}, ITEMS]) == [
        {"id": "a", "size": 5},
        {"id": "b", "size": 2},
    ]
    assert run("totals", [{"state": "on"}, ITEMS]) == [{"n": 2, "total": "7"}]
    assert run("by_size", [{"state": "on"}, ITEMS]) == [{"id": "b"}, {"id": "a"}]
    assert run("active", [{"state": "off"}, ITEMS]) == [{"id": "c", "size": 1}]
    for args in ([{}, ITEMS], []):
        with pytest.raises(kind_sql.AssetError) as excinfo:
            run("by_size", args)
        assert str(excinfo.value) == "missing parameter state"
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("nothing", [])
    assert str(excinfo.value) == "no entry nothing"
    path.write_text("SELECT 1;\n", encoding="utf-8", newline="")
    with pytest.raises(kind_sql.AssetError) as excinfo:
        run("active", [])
    assert str(excinfo.value) == "invalid layout: line 1: unexpected statement"