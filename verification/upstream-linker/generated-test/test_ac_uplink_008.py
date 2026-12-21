# hotdocs-criterion: sha256:8bd401b2688a62f4b99ff7c9885793be7864084a15f2a2f899c5882c9bd1e34b
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'

PROGRAM = (
    "import importlib.util as u,sys\n"
    "s=u.spec_from_file_location('up__foo',sys.argv[1])\n"
    "m=u.module_from_spec(s)\n"
    "s.loader.exec_module(m)\n"
    "print(m.double(21))"
)

EXPECTED_MESSAGE = (
    "up:comp-foo needs upfoo installed, with one hotdocs.projects entry point"
)


def write_project(repo_root, depends_on, toml):
    comp = repo_root / "specs" / "components" / "app" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(
        "---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n",
        encoding="utf-8",
    )
    if toml is not None:
        (repo_root / "hotdocs.toml").write_text(toml, encoding="utf-8")


def build_upstream_environment(tmp_path):
    up = tmp_path / "up"
    repo_root = tmp_path / "proj"

    foo_py = up / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text("def double(x):\n    return 2 * x\n", encoding="utf-8")

    foo_comp = up / "specs" / "components" / "foo" / "component.md"
    foo_comp.parent.mkdir(parents=True, exist_ok=True)
    foo_comp.write_text("---\nid: comp-foo\n---\n\n# Foo\n", encoding="utf-8")

    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n", encoding="utf-8")

    env = repo_root / ".hotdocs" / "env" / "python"
    env.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
    )
    py = str(env / "bin" / "python")

    site = next((env / "lib").glob("python*")) / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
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

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root, py


def write_shim(tmp_path):
    shim = tmp_path / "shim.py"
    shim.write_text(
        upstream_linker.shim_source("up", "upfoo", "foo"), encoding="utf-8"
    )
    return shim


def test_shim_works_where_upstream_installed(tmp_path):
    if sys.platform == "win32":
        pytest.skip("upstream environment needs a POSIX venv layout")
    up, repo_root, py = build_upstream_environment(tmp_path)
    shim = write_shim(tmp_path)

    proc = subprocess.run(
        [py, "-c", PROGRAM, str(tmp_path / "shim.py")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "42"


def test_shim_says_why_where_upstream_not_installed(tmp_path):
    if sys.platform == "win32":
        pytest.skip("upstream environment needs a POSIX venv layout")
    up, repo_root, py = build_upstream_environment(tmp_path)
    shim = write_shim(tmp_path)

    proc = subprocess.run(
        [sys.executable, "-c", PROGRAM, str(tmp_path / "shim.py")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0, proc.stdout
    assert EXPECTED_MESSAGE in proc.stderr