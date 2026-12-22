# hotdocs-criterion: sha256:f09d425fee8c16454ff7d78131f73186b45b0d2a204331ff7cd5e0806d00b46e
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'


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

    foo = up / "gen" / "foo" / "foo.py"
    foo.parent.mkdir(parents=True, exist_ok=True)
    foo.write_text("def double(x):\n    return 2 * x\n", encoding="utf-8")
    comp = up / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text("---\nid: comp-foo\n---\n\n# Foo\n", encoding="utf-8")

    lock = repo_root / "environments" / "python" / "requirements.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("# none\n", encoding="utf-8")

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
        "Metadata-Version: 2.1\nName: upfoo\nVersion: 1.2\n", encoding="utf-8"
    )
    (dist_info / "entry_points.txt").write_text(
        "[hotdocs.projects]\nup = upfoo_entry:tool_root\n", encoding="utf-8"
    )
    (site / "upfoo_entry.py").write_text(
        "def tool_root():\n    return " + repr(str(up)) + "\n", encoding="utf-8"
    )

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root, env, site


def change_distribution(up, repo_root, env, site):
    toml = TOML_UP.replace('distribution = "upfoo"', 'distribution = "nothere"')
    assert toml != TOML_UP
    (repo_root / "hotdocs.toml").write_text(toml, encoding="utf-8")


def entry_points_none(up, repo_root, env, site):
    (site / "upfoo-1.2.dist-info" / "entry_points.txt").write_text(
        "[console_scripts]\nx = upfoo_entry:tool_root\n", encoding="utf-8"
    )


def entry_points_two(up, repo_root, env, site):
    (site / "upfoo-1.2.dist-info" / "entry_points.txt").write_text(
        "[hotdocs.projects]\nup = upfoo_entry:tool_root\nup2 = upfoo_entry:tool_root\n",
        encoding="utf-8",
    )


def entry_point_raises(up, repo_root, env, site):
    cache = site / "__pycache__"
    if cache.is_dir():
        shutil.rmtree(cache)
    (site / "upfoo_entry.py").write_text(
        "def tool_root():\n    raise RuntimeError('boom')\n", encoding="utf-8"
    )


def remove_gen(up, repo_root, env, site):
    shutil.rmtree(up / "gen")


def remove_specs(up, repo_root, env, site):
    shutil.rmtree(up / "specs")
    assert (up / "gen").is_dir()


def broken_python(up, repo_root, env, site):
    py = env / "bin" / "python"
    # Unlink first so a symlinked interpreter is never written through.
    if py.is_symlink() or py.exists():
        py.unlink()
    py.write_text("#!/bin/sh\necho broken >&2\nexit 7\n", encoding="utf-8")
    py.chmod(py.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


CASES = [
    (
        "missing",
        change_distribution,
        lambda R: "upstream up: nothere is not installed in the python environment",
    ),
    (
        "no-entry-point",
        entry_points_none,
        lambda R: "upstream up: upfoo declares no hotdocs.projects entry point",
    ),
    (
        "two-entry-points",
        entry_points_two,
        lambda R: "upstream up: upfoo declares 2 hotdocs.projects entry points",
    ),
    (
        "entry-point-fails",
        entry_point_raises,
        lambda R: "upstream up: upfoo's hotdocs.projects entry point failed: RuntimeError: boom",
    ),
    (
        "no-gen",
        remove_gen,
        lambda R: "upstream up: tool root " + R + " has no gen/",
    ),
    (
        "no-specs",
        remove_specs,
        lambda R: "upstream up: tool root " + R + " has no specs/",
    ),
    (
        "broken-python",
        broken_python,
        lambda R: "upstream lookup failed: broken",
    ),
]


@pytest.mark.parametrize(
    "change, expected", [(c[1], c[2]) for c in CASES], ids=[c[0] for c in CASES]
)
def test_ac_uplink_006(tmp_path, change, expected):
    if sys.platform == "win32":
        pytest.skip("upstream environment needs a POSIX venv layout")

    up, repo_root, env, site = build_upstream_environment(tmp_path)
    R = str(up.resolve())

    change(up, repo_root, env, site)

    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.resolve(repo_root)

    assert str(excinfo.value) == expected(R)