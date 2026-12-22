# hotdocs-criterion: sha256:258cdd492a0c5261f504e30d17e15ef53e88f1a626d035827f0cdfb5a1ae5345
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
)

TOML_ZED_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "zed"\ndistribution = "upfoo"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_project(repo_root, depends_on, toml):
    comp = repo_root / "specs" / "components" / "app" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(
        "---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n"
    )
    if toml is not None:
        (repo_root / "hotdocs.toml").write_text(toml)


def write_lock(repo_root):
    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n")


def build_upstream_environment(tmp_path):
    up = tmp_path / "up"
    repo_root = tmp_path / "proj"

    foo = up / "gen" / "foo" / "foo.py"
    foo.parent.mkdir(parents=True, exist_ok=True)
    foo.write_text("def double(x):\n    return 2 * x\n")
    comp = up / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text("---\nid: comp-foo\n---\n\n# Foo\n")

    repo_root.mkdir(parents=True, exist_ok=True)
    write_lock(repo_root)

    env = repo_root / ".hotdocs" / "env" / "python"
    env.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
    )

    site = next((env / "lib").glob("python*")) / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    dist_info = site / "upfoo-1.2.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n"
    )
    (dist_info / "entry_points.txt").write_text(
        "[hotdocs.projects]\nup = upfoo_entry:tool_root\n"
    )
    (site / "upfoo_entry.py").write_text(
        "def tool_root():\n    return " + repr(str(up)) + "\n"
    )

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root


def skip_on_windows():
    if sys.platform == "win32":
        pytest.skip("upstream environment tests do not run on Windows")


def test_resolve_returns_the_upstream(tmp_path):
    skip_on_windows()
    up, repo_root = build_upstream_environment(tmp_path)

    result = upstream_linker.resolve(repo_root)

    assert result == {
        "up": {"distribution": "upfoo", "version": "1.2", "root": up.resolve()}
    }
    assert list(result) == ["up"]
    entry = result["up"]
    assert set(entry) == {"distribution", "version", "root"}
    assert isinstance(field(entry, "root"), Path)
    assert field(entry, "root") == up.resolve()


def test_resolve_with_no_upstream_needs_no_environment(tmp_path):
    skip_on_windows()
    repo_root = tmp_path / "proj"
    repo_root.mkdir(parents=True, exist_ok=True)
    write_lock(repo_root)
    assert not (repo_root / "hotdocs.toml").exists()
    assert not (repo_root / ".hotdocs" / "env" / "python").exists()

    result = upstream_linker.resolve(repo_root)

    assert result == {}


def test_resolve_keeps_declaration_order(tmp_path):
    skip_on_windows()
    up, repo_root = build_upstream_environment(tmp_path)
    (repo_root / "hotdocs.toml").write_text(TOML_ZED_UP)

    result = upstream_linker.resolve(repo_root)

    assert list(result) == ["zed", "up"]
    for name in ("zed", "up"):
        entry = result[name]
        root = field(entry, "root")
        assert isinstance(root, Path)
        assert root == up.resolve()
        assert field(entry, "distribution") == "upfoo"
        assert field(entry, "version") == "1.2"