# hotdocs-criterion: sha256:aacfe1324659c7375204fdcb49602b333f2f3e2d9df9d7d0fdb8864235e03e9f
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_component(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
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
    return comp


def make_fixtures(repo_root, files):
    fixtures = repo_root / "specs" / "components" / "foo" / "acceptance" / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (fixtures / name).write_text(text)
    return fixtures


def test_fixture_package_written_and_importable(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    make_component(repo_root)
    make_fixtures(repo_root, {"helper.py": "VALUE = 2\n"})

    tests_dir = repo_root / "t"
    tests_dir.mkdir()
    test_file = tests_dir / "test_uses_helper.py"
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

        interpreter = field(env, "interpreter")
        run_env = dict(os.environ)
        run_env["PYTHONPATH"] = str(plugin_dir)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))
        cmd = [
            interpreter,
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
        ] + list(env.pytest_args()) + [str(test_file)]
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=run_env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
    finally:
        env.close()


def test_fixture_that_raises_fails_prepare(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    make_component(repo_root)
    make_fixtures(
        repo_root,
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


def test_fixture_name_not_identifier_fails_prepare(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    make_component(repo_root)
    make_fixtures(
        repo_root,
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


def test_no_fixtures_directory_writes_only_plugin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    make_component(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        names = sorted(p.name for p in Path(plugin_dir).iterdir())
        assert names == ["hotdocs_run_plugins.py"]
    finally:
        env.close()