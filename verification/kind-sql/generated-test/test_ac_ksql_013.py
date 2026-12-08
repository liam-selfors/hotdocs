# hotdocs-criterion: sha256:5693b2cc5485bc659c70a1776ac0035509f06766b36fe98cf5dd03bb9877f322
import shutil

import pytest

import kind_sql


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

T = {
    "tasks": [
        {"id": "t1", "owner": "ann", "status": "open", "priority": 2},
        {"id": "t2", "owner": "ann", "status": "open", "priority": 3},
        {"id": "t3", "owner": "bob", "status": "done", "priority": 5},
        {"id": "t4", "owner": "bob", "status": "open", "priority": 1},
    ],
    "owners": [{"name": "ann"}, {"name": "bob"}, {"name": "cy"}],
}

STRONG = [
    ("open_tasks", [{}, T], [{"id": "t1", "owner": "ann"}, {"id": "t2", "owner": "ann"}]),
    (
        "owner_load",
        [{}, T],
        [{"n": 0, "name": "bob"}, {"n": 0, "name": "cy"}, {"n": 2, "name": "ann"}],
    ),
    ("busy", [{}, T], [{"name": "ann"}]),
]
WEAK = STRONG[:2]

EXPECTED_DESCRIPTIONS = [
    "3: <> -> =",
    "3: AND -> OR",
    "3: >= -> <",
    "3: 2 -> 3",
    "7: LEFT -> (removed)",
    "7: = -> <>",
    "11: > -> <=",
    "11: 1 -> 2",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_c(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(C_SQL, encoding="utf-8", newline="")
    return path


def suite_kills(path, suite):
    run = kind_sql.asset_runner(path)
    for name, args, expected in suite:
        try:
            result = run(name, args)
        except kind_sql.AssetError:
            return True
        if result != expected:
            return True
    return False


@pytest.fixture(scope="module")
def outcome(tmp_path_factory):
    assert shutil.which("duckdb") is not None, "duckdb must be on PATH"
    base = tmp_path_factory.mktemp("calib")
    original = write_c(base / "orig" / "c.sql")
    sites = kind_sql.strength_sites(original)
    descriptions = [field(s, "description") for s in sites]

    unmutated = {}
    for label, suite in (("strong", STRONG), ("weak", WEAK)):
        run = kind_sql.asset_runner(original)
        unmutated[label] = [(run(name, args), expected) for name, args, expected in suite]

    killed = {"strong": [], "weak": []}
    for i, site in enumerate(sites):
        for label, suite in (("strong", STRONG), ("weak", WEAK)):
            copy = write_c(base / ("m" + str(i) + "_" + label) / "c.sql")
            kind_sql.apply_site(copy, site)
            if suite_kills(copy, suite):
                killed[label].append(field(site, "description"))
    return {"descriptions": descriptions, "unmutated": unmutated, "killed": killed}


def test_site_descriptions_exact(outcome):
    assert outcome["descriptions"] == EXPECTED_DESCRIPTIONS


def test_suites_pass_unmutated(outcome):
    for label in ("strong", "weak"):
        for result, expected in outcome["unmutated"][label]:
            assert result == expected


def test_strong_suite_kills_all(outcome):
    killed = outcome["killed"]["strong"]
    assert len(outcome["descriptions"]) == 8
    assert killed == EXPECTED_DESCRIPTIONS
    assert len(killed) / 8 >= 0.8


def test_weak_suite_kills_six_below_bar(outcome):
    killed = outcome["killed"]["weak"]
    assert len(killed) == 6
    assert len(killed) / 8 < 0.8
    survivors = [d for d in outcome["descriptions"] if d not in killed]
    assert survivors == ["11: > -> <=", "11: 1 -> 2"]