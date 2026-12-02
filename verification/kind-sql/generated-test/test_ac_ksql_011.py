# hotdocs-criterion: sha256:58233e5f1695c10db783c75edec2c3d8599be9fce88921e4e7b4f5e219990483
import kind_sql


M_SQL = (
    "CREATE OR REPLACE VIEW v AS\n"
    "SELECT DISTINCT a.k - 2 AS d, -a.z AS nz, 'a<>b' AS s, \"x=y\" + 1 AS q,\n"
    "  a.j->>'k' AS jk, struct_pack(k := 1.5) AS p, a.y::INT AS i,\n"
    "  min(a.y) AS lo, MAX (a.y) AS hi, t1.c1 AS c1 -- 8 > 9\n"
    "FROM a JOIN b ON a.x != b.x LEFT JOIN c ON c.k IS NULL inner join d USING (k)\n"
    "WHERE NOT a.n <= 3 /* x >= 1 */ OR a.g = true AND -a.h < 0 AND a.f is not null;\n"
)

EXPECTED = [
    "2: DISTINCT -> (removed)", "2: - -> +", "2: 2 -> 3", "2: + -> -",
    "2: 1 -> 2", "4: min -> max", "4: MAX -> MIN", "5: JOIN -> LEFT JOIN",
    "5: != -> =", "5: LEFT -> (removed)", "5: NULL -> NOT NULL",
    "6: NOT -> (removed)", "6: <= -> >", "6: 3 -> 4", "6: OR -> AND",
    "6: = -> <>", "6: true -> false", "6: AND -> OR", "6: < -> >=",
    "6: 0 -> 1", "6: AND -> OR", "6: not -> (removed)",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_ksql_011_strength_sites_of_m_sql(tmp_path):
    path = tmp_path / "m.sql"
    path.write_text(M_SQL, encoding="utf-8", newline="")

    sites = kind_sql.strength_sites(path)

    descriptions = [field(s, "description") for s in sites]
    assert descriptions == EXPECTED

    assert sites[1] == {"description": "2: - -> +", "offset": 48, "token": "-", "swap": "+"}

    for site in sites:
        assert isinstance(site, dict)
        assert set(site.keys()) == {"description", "offset", "token", "swap"}
        offset = site["offset"]
        token = site["token"]
        assert M_SQL[offset:offset + len(token)] == token


def test_ac_ksql_011_structural_error_gives_no_sites(tmp_path):
    path = tmp_path / "bad.sql"
    path.write_text("SELECT 1;\n", encoding="utf-8", newline="")

    assert kind_sql.strength_sites(path) == []