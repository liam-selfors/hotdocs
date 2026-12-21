# hotdocs-criterion: sha256:852bea83a949ba5a9bd42efd98a4fd6e3821204a65aabe3fe83acff8b1ec686b
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


SHIM = "gen/up--foo/up__foo.py"

TOML_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
)

LOCK_TEXT = "# none\n"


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
    foo_md = up / "specs" / "components" / "foo" / "component.md"
    foo_md.parent.mkdir(parents=True, exist_ok=True)
    foo_md.write_text("---\nid: comp-foo\n---\n\n# Foo\n", encoding="utf-8")

    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(LOCK_TEXT, encoding="utf-8")

    env = repo_root / ".hotdocs" / "env" / "python"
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

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root


def write_stand_in(repo_root, log_path, result):
    stand_in_dir = repo_root / "gen" / "kind-python"
    stand_in_dir.mkdir(parents=True, exist_ok=True)
    cache = stand_in_dir / "__pycache__"
    if cache.exists():
        shutil.rmtree(cache)
    source = (
        "KIND = " + repr("python") + "\n"
        "GATE_VERSION = " + repr("kind-python@2.0.0") + "\n"
        "\n"
        "\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", " + repr("a") + ", encoding=" + repr("utf-8") + ") as f:\n"
        "        f.write(str(repo_root) + " + repr("\n") + ")\n"
        "    return " + repr(result) + "\n"
    )
    (stand_in_dir / "kind_python.py").write_text(source, encoding="utf-8")


def test_ac_uplink_011(tmp_path):
    if sys.platform == "win32":
        pytest.skip("the upstream environment needs a POSIX venv layout")

    up, repo_root = build_upstream_environment(tmp_path)
    log_path = tmp_path / "provision.log"
    write_stand_in(
        repo_root,
        log_path,
        {
            "ok": True,
            "reason": "",
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        },
    )

    old = repo_root / "gen" / "old--thing"
    old.mkdir(parents=True, exist_ok=True)
    (old / "x.py").write_text("X = 1\n", encoding="utf-8")

    expected_text = upstream_linker.shim_source("up", "upfoo", "foo")
    shim_file = repo_root / SHIM

    # First sync
    result = upstream_linker.sync(repo_root)
    assert result == {"written": [SHIM], "removed": ["gen/old--thing"]}
    assert shim_file.is_file()
    assert shim_file.read_bytes() == expected_text.encode("utf-8")
    assert not old.exists()
    assert (repo_root / "gen" / "kind-python").exists()
    assert log_path.read_text(encoding="utf-8") == str(repo_root) + "\n"

    assert upstream_linker.check(repo_root) == []

    # Second sync: nothing to do
    result = upstream_linker.sync(repo_root)
    assert result == {"written": [], "removed": []}

    # Shim overwritten with "x"
    shim_file.write_text("x", encoding="utf-8")
    result = upstream_linker.sync(repo_root)
    assert result == {"written": [SHIM], "removed": []}
    assert shim_file.read_bytes() == expected_text.encode("utf-8")

    # provision fails, shim removed
    reason = "python environment: requirements.lock does not pin pytest"
    lock_sha = "sha256:" + hashlib.sha256(LOCK_TEXT.encode("utf-8")).hexdigest()
    write_stand_in(
        repo_root,
        log_path,
        {
            "ok": False,
            "reason": reason,
            "versions": {},
            "lockfile_sha256": lock_sha,
            "interpreter": None,
        },
    )
    shim_file.unlink()
    assert not shim_file.exists()

    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.sync(repo_root)
    assert str(excinfo.value) == reason
    assert not shim_file.exists()