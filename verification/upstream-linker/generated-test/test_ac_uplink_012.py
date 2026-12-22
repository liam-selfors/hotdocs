# hotdocs-criterion: sha256:cac761d4251e288fb66b0de10dd9cf907d26ccf22249523bb54832fb232474ff
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'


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


def build_upstream_environment(tmp_path, toml):
    up = tmp_path / "up"
    repo_root = tmp_path / "proj"

    foo_py = up / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text("def double(x):\n    return 2 * x\n", encoding="utf-8")
    foo_md = up / "specs" / "components" / "foo" / "component.md"
    foo_md.parent.mkdir(parents=True, exist_ok=True)
    foo_md.write_text("---\nid: comp-foo\n---\n\n# Foo\n", encoding="utf-8")

    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n", encoding="utf-8")

    env = repo_root / ".hotdocs" / "env" / "python"
    env.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
    )

    site = next((env / "lib").glob("python*")) / "site-packages"
    dist_info = site / "upfoo-1.2.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n", encoding="utf-8"
    )
    (dist_info / "entry_points.txt").write_text(
        "[hotdocs.projects]\nup = upfoo_entry:tool_root\n", encoding="utf-8"
    )
    (site / "upfoo_entry.py").write_text(
        "def tool_root():\n    return " + repr(str(up)) + "\n", encoding="utf-8"
    )

    write_project(repo_root, "[up:comp-foo]", toml)
    return up, repo_root


def write_kind_python_stand_in(repo_root, log_path):
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "KIND = 'python'\n"
        "GATE_VERSION = 'kind-python@2.0.0'\n"
        "\n"
        "\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {\n"
        "        'ok': True,\n"
        "        'reason': '',\n"
        "        'versions': {},\n"
        "        'lockfile_sha256': None,\n"
        "        'interpreter': None,\n"
        "    }\n"
    )
    path.write_text(source, encoding="utf-8")
    return path


def test_empty_depends_on_without_lock_writes_nothing(tmp_path):
    repo_root = tmp_path / "proj"
    write_project(repo_root, "[]", None)

    result = upstream_linker.sync(repo_root)

    assert result == {"written": [], "removed": []}
    assert not (repo_root / "gen").exists()


def test_undeclared_upstream_name_raises(tmp_path):
    repo_root = tmp_path / "proj"
    write_project(repo_root, "[zz:comp-q]", None)

    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.sync(repo_root)

    assert str(excinfo.value) == "zz:comp-q: hotdocs.toml declares no upstream zz"


def test_malformed_qualified_id_raises(tmp_path):
    repo_root = tmp_path / "proj"
    write_project(repo_root, '["Bad:thing"]', None)

    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.sync(repo_root)

    assert str(excinfo.value) == "Bad:thing is not <upstream>:comp-<slug>"


def test_uninstalled_distribution_raises_before_writing(tmp_path):
    if sys.platform == "win32":
        pytest.skip("the upstream environment is not built on Windows")

    toml = TOML_UP.replace('distribution = "upfoo"', 'distribution = "nothere"')
    assert 'distribution = "nothere"' in toml
    up, repo_root = build_upstream_environment(tmp_path, toml)

    log_path = tmp_path / "provision.log"
    write_kind_python_stand_in(repo_root, log_path)

    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.sync(repo_root)

    assert (
        str(excinfo.value)
        == "upstream up: nothere is not installed in the python environment"
    )
    assert not (repo_root / "gen" / "up--foo").exists()

    # With a lock, kind-python's provision runs before resolve (R-UPLINK-007 step 2).
    assert log_path.is_file()
    assert log_path.read_text(encoding="utf-8").splitlines() == [str(repo_root)]