# hotdocs-criterion: sha256:9c3a3ecb7b06aabee1e23ccdff569bb7ec698f82c12e9002a07a3c3226247033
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
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/foo/\n"
        + "---\n"
        + "\n"
        + "# Foo\n"
    )
    (comp_dir / "component.md").write_text(text)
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


def test_helper_fixture_is_packaged_and_importable(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_bytes(b"VALUE = 2\n")

    test_source = (
        "from hotdocs_fixtures import helper\n"
        + "\n"
        + "\n"
        + "def test_helper_value():\n"
        + "    assert hotdocs_fixtures_value() == " + repr(2) + "\n"
        + "\n"
        + "\n"
        + "def hotdocs_fixtures_value():\n"
        + "    import hotdocs_fixtures.helper\n"
        + "    assert hotdocs_fixtures.helper is helper\n"
        + "    return hotdocs_fixtures.helper.VALUE\n"
    )
    test_file = repo_root / "test_uses_shared_fixture.py"
    test_file.write_text(test_source)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        assert plugin_dir is not None
        listing = sorted(
            p.name for p in (Path(plugin_dir) / "hotdocs_fixtures").iterdir()
        )
        assert listing == ["__init__.py", "helper.py"]

        pkg = Path(plugin_dir) / "hotdocs_fixtures"
        assert (pkg / "__init__.py").read_bytes() == b""
        assert (pkg / "helper.py").read_bytes() == b"VALUE = 2\n"

        interpreter = field(env, "interpreter")
        run_env = dict(os.environ)
        run_env.pop("PYTHONPATH", None)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))
        run_env["PYTHONPATH"] = str(plugin_dir)
        cmd = (
            [interpreter, "-m", "pytest", "-q"]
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
        assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
        assert "1 passed" in proc.stdout, proc.stdout + "\n" + proc.stderr
    finally:
        close_env(env)


def test_broken_fixture_reports_import_failure(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_bytes(b"VALUE = 2\n")
    (fx / "broken.py").write_bytes(b"raise RuntimeError('boom')\n")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == (
            "fixture specs/components/foo/acceptance/fixtures/broken.py"
            " failed to import: RuntimeError: boom"
        )
    finally:
        close_env(env)


def test_non_identifier_fixture_name_is_rejected(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root)
    fx = fixtures_dir(repo_root)
    (fx / "helper.py").write_bytes(b"VALUE = 2\n")
    (fx / "2nd.py").write_bytes(b"X = 1\n")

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
        plugin_dir = field(env, "plugin_dir")
        assert plugin_dir is not None
        listing = sorted(p.name for p in Path(plugin_dir).iterdir())
        assert listing == ["hotdocs_run_plugins.py"]
    finally:
        close_env(env)