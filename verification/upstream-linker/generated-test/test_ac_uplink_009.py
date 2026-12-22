# hotdocs-criterion: sha256:f779a560c90f75aaf91c1232d53ab158d273cac832ed7f41fd01ff0d259de183
"""AC-UPLINK-009: check() returns findings, never raises, and starts no
process where nothing is declared (R-UPLINK-006)."""

import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_project(repo_root, depends_on, toml):
    comp = repo_root / "specs" / "components" / "app" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(
        "---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n",
        encoding="utf-8",
    )
    if toml is not None:
        (repo_root / "hotdocs.toml").write_text(toml, encoding="utf-8")


def write_lock(repo_root):
    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n", encoding="utf-8")


def normalize(findings):
    assert isinstance(findings, list)
    return [
        {"file": field(f, "file"), "message": field(f, "message")}
        for f in findings
    ]


@pytest.fixture
def repo_root(tmp_path):
    if sys.platform == "win32":
        pytest.skip("not supported on Windows")
    root = tmp_path / "proj"
    root.mkdir()
    return root


def test_nothing_declared_with_lock_and_no_environment(repo_root):
    write_project(repo_root, "[]", None)
    write_lock(repo_root)
    assert not (repo_root / ".hotdocs" / "env" / "python").exists()

    result = upstream_linker.check(Path(repo_root))

    assert normalize(result) == []


def test_upstream_not_a_list_of_tables(repo_root):
    write_project(repo_root, "[]", 'upstream = "x"\n')

    result = upstream_linker.check(Path(repo_root))

    assert normalize(result) == [
        {
            "file": "hotdocs.toml",
            "message": "hotdocs.toml: upstream must be a list of [[upstream]] tables",
        }
    ]


def test_malformed_and_undeclared_qualified_ids(repo_root):
    write_project(repo_root, '["up:comp-foo", "Bad:thing", "zz:comp-q"]', None)
    assert not (repo_root / "environments").exists()

    result = upstream_linker.check(Path(repo_root))

    assert normalize(result) == [
        {
            "file": "specs/components/app/component.md",
            "message": "Bad:thing is not <upstream>:comp-<slug>",
        },
        {
            "file": "specs/components/app/component.md",
            "message": "up:comp-foo: hotdocs.toml declares no upstream up",
        },
        {
            "file": "specs/components/app/component.md",
            "message": "zz:comp-q: hotdocs.toml declares no upstream zz",
        },
    ]


def test_stale_shim_directory(repo_root):
    write_project(repo_root, "[]", None)
    (repo_root / "gen" / "old--thing").mkdir(parents=True)

    result = upstream_linker.check(Path(repo_root))

    assert normalize(result) == [
        {"file": "gen/old--thing", "message": "run hotdocs upstream sync"}
    ]


def test_declared_upstream_with_lock_and_no_environment(repo_root):
    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    write_lock(repo_root)
    assert not (repo_root / ".hotdocs" / "env" / "python").exists()

    result = upstream_linker.check(Path(repo_root))

    assert normalize(result) == [
        {
            "file": "hotdocs.toml",
            "message": "python environment not built: run hotdocs upstream sync",
        },
        {"file": "gen/up--foo/up__foo.py", "message": "run hotdocs upstream sync"},
    ]