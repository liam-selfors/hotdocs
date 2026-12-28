# hotdocs-criterion: sha256:c5f1b65add81fee176b0de81a2b7b501986556b53f0774d7d7dfa03801132e75
import os
import subprocess
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "---\n"
    "\n"
    "# Foo\n"
)


def make_repo(root, fixtures=None):
    root.mkdir(parents=True, exist_ok=True)
    comp = root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    if fixtures is not None:
        fdir = comp / "acceptance" / "fixtures"
        fdir.mkdir(parents=True)
        for name, text in fixtures.items():
            (fdir / name).write_text(text)
    return root


def test_fixture_package_written_and_importable(tmp_path):
    repo_root = make_repo(tmp_path / "repo", {"helper.py": "VALUE = 2\n"})
    test_file = repo_root / "test_uses_helper.py"
    test_file.write_text(
        "from hotdocs_fixtures import helper\n"
        "\n"
        "\n"
        "def test_value():\n"
        "    assert helper.VALUE == " + repr(2) + "\n"
    )

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        names = sorted(p.name for p in (Path(plugin_dir) / "hotdocs_fixtures").iterdir())
        assert names == ["__init__.py", "helper.py"]
        assert (Path(plugin_dir) / "hotdocs_fixtures" / "__init__.py").read_bytes() == b""
        assert (Path(plugin_dir) / "hotdocs_fixtures" / "helper.py").read_bytes() == b"VALUE = 2\n"

        run_env = dict(os.environ)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))
        run_env["PYTHONPATH"] = plugin_dir
        run_env["PYTHONDONTWRITEBYTECODE"] = "1"
        cmd = [
            field(env, "interpreter"),
            "-m",
            "pytest",
            *env.pytest_args(),
            "-q",
            "-p",
            "no:cacheprovider",
            str(test_file),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=run_env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    finally:
        env.close()


def test_fixture_that_raises_on_import(tmp_path):
    repo_root = make_repo(
        tmp_path / "repo",
        {
            "helper.py": "VALUE = 2\n",
            "broken.py": "raise RuntimeError('boom')\n",
        },
    )
    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == (
            "fixture specs/components/foo/acceptance/fixtures/broken.py "
            "failed to import: RuntimeError: boom"
        )
    finally:
        env.close()


def test_fixture_name_not_identifier(tmp_path):
    repo_root = make_repo(
        tmp_path / "repo",
        {
            "helper.py": "VALUE = 2\n",
            "2nd.py": "X = 1\n",
        },
    )
    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == (
            "fixture specs/components/foo/acceptance/fixtures/2nd.py: "
            "name is not an identifier"
        )
    finally:
        env.close()


def test_no_fixtures_directory(tmp_path):
    repo_root = make_repo(tmp_path / "repo", None)
    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        assert sorted(os.listdir(plugin_dir)) == ["hotdocs_run_plugins.py"]
    finally:
        env.close()