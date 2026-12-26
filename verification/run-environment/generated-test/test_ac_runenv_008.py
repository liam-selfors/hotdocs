# hotdocs-criterion: sha256:360680a3842ab31dec21cc1cadb1ee2b9e412c00620952e5d0166280c4abe490
import os
import subprocess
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

INNER_TEST = (
    "from hotdocs_fixtures import helper\n"
    "import hotdocs_fixtures\n"
    "\n"
    "\n"
    "def test_helper_value():\n"
    "    assert hotdocs_fixtures.helper.VALUE == 2\n"
    "    assert helper.VALUE == 2\n"
)


def make_repo(root, fixtures):
    root.mkdir(parents=True, exist_ok=True)
    comp = root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD)
    if fixtures is not None:
        fx = comp / "acceptance" / "fixtures"
        fx.mkdir(parents=True)
        for name, text in fixtures.items():
            (fx / name).write_text(text)
    return root


def test_ac_runenv_008_helper_fixture_is_packaged_and_importable(tmp_path):
    repo_root = make_repo(tmp_path / "repo", {"helper.py": "VALUE = 2\n"})
    checks = repo_root / "checks"
    checks.mkdir()
    test_file = checks / "test_uses_helper.py"
    test_file.write_text(INNER_TEST)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        pkg = Path(plugin_dir) / "hotdocs_fixtures"
        listing = sorted(p.name for p in pkg.iterdir())
        assert listing == ["__init__.py", "helper.py"]
        assert (pkg / "__init__.py").read_bytes() == b""
        assert (pkg / "helper.py").read_bytes() == b"VALUE = 2\n"

        run_env = dict(os.environ)
        run_env.pop("PYTEST_ADDOPTS", None)
        run_env["PYTHONPATH"] = str(plugin_dir)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))
        cmd = (
            [field(env, "interpreter"), "-m", "pytest"]
            + list(env.pytest_args())
            + ["-p", "no:cacheprovider", str(test_file)]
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
        env.close()


def test_ac_runenv_008_fixture_that_raises_fails_prepare(tmp_path):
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
            "fixture specs/components/foo/acceptance/fixtures/broken.py"
            " failed to import: RuntimeError: boom"
        )
    finally:
        env.close()


def test_ac_runenv_008_non_identifier_fixture_name_fails_prepare(tmp_path):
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
            "fixture specs/components/foo/acceptance/fixtures/2nd.py:"
            " name is not an identifier"
        )
    finally:
        env.close()


def test_ac_runenv_008_no_fixtures_directory_writes_no_package(tmp_path):
    repo_root = make_repo(tmp_path / "repo", None)
    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = Path(field(env, "plugin_dir"))
        listing = sorted(p.name for p in plugin_dir.iterdir())
        assert listing == ["hotdocs_run_plugins.py"]
    finally:
        env.close()