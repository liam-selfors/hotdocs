# hotdocs-criterion: sha256:36dc67ca91f87d217ab194859df2517c256e1a0f3a863e0ddac2c7802c1b7490
"""AC-UPLINK-013 (covers R-UPLINK-007): `hotdocs upstream sync` CLI output and exit codes."""

import subprocess
import sys
from pathlib import Path

import pytest

import upstream_linker


TOML_UP = (
    '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n'
    '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'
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

    write_project(repo_root, "[up:comp-foo]", TOML_UP)
    return up, repo_root


def write_kind_python_stand_in(repo_root, log_path):
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "KIND = " + repr("python") + "\n"
        "GATE_VERSION = " + repr("kind-python@2.0.0") + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(LOG, " + repr("a") + ", encoding=" + repr("utf-8") + ") as f:\n"
        "        f.write(str(repo_root) + " + repr("\n") + ")\n"
        "    return {" + repr("ok") + ": True, "
        + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {}, "
        + repr("lockfile_sha256") + ": None, "
        + repr("interpreter") + ": None}\n"
    )
    path.write_text(src, encoding="utf-8")
    return path


def test_ac_uplink_013_sync_cli(tmp_path, capsys):
    if sys.platform == "win32":
        pytest.skip("the upstream environment needs a POSIX venv layout")

    up, repo_root = build_upstream_environment(tmp_path)
    log_path = tmp_path / "provision.log"
    write_kind_python_stand_in(repo_root, log_path)
    capsys.readouterr()

    # First sync writes the shim.
    code = upstream_linker.main(["upstream", "sync", "--repo-root", str(repo_root)])
    out, err = capsys.readouterr()
    assert code == 0, err
    assert out.splitlines() == [
        "wrote gen/up--foo/up__foo.py",
        "upstream shims: 1 current",
    ]
    assert (repo_root / "gen" / "up--foo" / "up__foo.py").is_file()

    # Second sync: everything current, nothing written.
    args = ["upstream", "sync", "--repo-root=" + str(repo_root)]
    code = upstream_linker.main(args)
    out, err = capsys.readouterr()
    assert code == 0, err
    assert out.splitlines() == ["upstream shims: 1 current"]

    # A stale shim directory is removed.
    old = repo_root / "gen" / "old--thing"
    old.mkdir(parents=True)
    code = upstream_linker.main(args)
    out, err = capsys.readouterr()
    assert code == 0, err
    assert out.splitlines() == [
        "removed gen/old--thing",
        "upstream shims: 1 current",
    ]
    assert not old.exists()

    # A distribution that is not installed is a configuration error.
    (repo_root / "hotdocs.toml").write_text(
        TOML_UP.replace('distribution = "upfoo"', 'distribution = "nothere"'),
        encoding="utf-8",
    )
    code = upstream_linker.main(args)
    out, err = capsys.readouterr()
    assert code == 3
    assert out == ""
    assert err.splitlines() == [
        "upstream sync: upstream up: nothere is not installed in the python environment"
    ]


@pytest.mark.parametrize(
    "argv",
    [
        ["upstream", "sync", "--bogus"],
        ["upstream", "sync", "--repo-root"],
        ["upstream", "link"],
        ["sync"],
    ],
)
def test_ac_uplink_013_usage_errors(argv, capsys):
    capsys.readouterr()
    code = upstream_linker.main(list(argv))
    out, err = capsys.readouterr()
    assert code == 2
    lines = err.splitlines()
    assert lines, "expected a usage error on stderr"
    assert lines[0].startswith("usage error: ")