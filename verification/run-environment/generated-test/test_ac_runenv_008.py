# hotdocs-criterion: sha256:f4718dd150ca6d99f40a3157aebd250e6db406e2b90f6f5ce3ddd27eb579071e
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_component(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: comp-foo\n"
        + "title: Foo\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/foo/\n"
        + "---\n"
        + "\n"
        + "# Foo\n"
    )
    (comp_dir / "component.md").write_text(text)
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    return comp_dir


def fixtures_dir(repo_root):
    d = repo_root / "specs" / "components" / "foo" / "acceptance" / "fixtures"
    d.mkdir(parents=True, exist_ok=True)
    return d


def close_env(env):
    try:
        env.close()
    except Exception:
        pass


def test_shared_fixture_is_copied_and_importable(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_text("VALUE = 2\n")

    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True)
    test_file = test_dir / "test_uses_helper.py"
    test_file.write_text(
        "from hotdocs_fixtures import helper\n"
        + "\n"
        + "\n"
        + "def test_value():\n"
        + "    assert helper.VALUE == 2\n"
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
        cmd = (
            [interpreter, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            + list(env.pytest_args())
            + [str(test_file)]
        )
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
        close_env(env)


def test_fixture_that_raises_on_import_fails_prepare(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_text("VALUE = 2\n")
    (fx / "broken.py").write_text("raise RuntimeError('boom')\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == (
            "fixture specs/components/foo/acceptance/fixtures/broken.py"
            " failed to import: RuntimeError: boom"
        )
    finally:
        close_env(env)


def test_fixture_name_not_identifier_fails_prepare(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_text("VALUE = 2\n")
    (fx / "2nd.py").write_text("X = 1\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == (
            "fixture specs/components/foo/acceptance/fixtures/2nd.py:"
            " name is not an identifier"
        )
    finally:
        close_env(env)


def test_no_fixtures_directory_writes_only_plugin(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = Path(field(env, "plugin_dir"))
        assert sorted(p.name for p in plugin_dir.iterdir()) == ["hotdocs_run_plugins.py"]
    finally:
        close_env(env)