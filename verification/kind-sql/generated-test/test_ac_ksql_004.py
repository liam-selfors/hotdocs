# hotdocs-criterion: sha256:a99dd822d73436a837fdf3604a0abd2754a34f7887629f968367c74be71353d2
import kind_sql


R_SQL = (
    "CREATE OR REPLACE VIEW active AS\n"
    "SELECT id, size FROM items WHERE state = '{state}';\n"
    "CREATE OR REPLACE VIEW totals AS\n"
    "SELECT count(*) AS n, sum(size) AS total FROM active;\n"
    "-- name: by_size\n"
    "SELECT id FROM active ORDER BY size;\n"
)

C_SQL = (
    "CREATE OR REPLACE VIEW open_tasks AS\n"
    "SELECT id, owner FROM tasks\n"
    "WHERE status <> 'done' AND priority >= 2;\n"
    "\n"
    "CREATE OR REPLACE VIEW owner_load AS\n"
    "SELECT o.name, count(t.id) AS n\n"
    "FROM owners o LEFT JOIN open_tasks t ON t.owner = o.name\n"
    "GROUP BY o.name;\n"
    "\n"
    "-- name: busy\n"
    "SELECT name FROM owner_load WHERE n > 1 ORDER BY name;\n"
)

DUP_SQL = "CREATE OR REPLACE VIEW a AS SELECT 1 AS x;\n-- name: a\nSELECT 2;\n"

BAD_BYTES = b"SELECT 1; -- \xff\n"


def test_ac_ksql_004_surface_names(tmp_path, monkeypatch):
    empty_dir = tmp_path / "empty_bin"
    empty_dir.mkdir()
    monkeypatch.setenv("PATH", str(empty_dir))

    r = tmp_path / "r.sql"
    r.write_text(R_SQL, encoding="utf-8", newline="")
    c = tmp_path / "c.sql"
    c.write_text(C_SQL, encoding="utf-8", newline="")
    dup = tmp_path / "dup.sql"
    dup.write_text(DUP_SQL, encoding="utf-8", newline="")
    bad = tmp_path / "bad.sql"
    bad.write_bytes(BAD_BYTES)

    assert kind_sql.surface(r) == {"names": ["active", "by_size", "totals"]}
    assert kind_sql.surface(c) == {"names": ["busy", "open_tasks", "owner_load"]}
    assert kind_sql.surface(dup) == {"names": []}
    assert kind_sql.surface(bad) == {"names": []}