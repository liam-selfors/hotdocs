# hotdocs-criterion: sha256:602b732f4ff9251da662a967ce432ed84743087e8467911e9ee461ced7531273
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


KIND_FAKE_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "\n"
    "class AssetError(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(asset_file):\n"
    "    return {'names': []}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'},\n"
    "            'lockfile_sha256': None, 'interpreter': None}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake kind text.'}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    path = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in path.read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise AssetError('no entry ' + entry)\n"
    "\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return []\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    return None\n"
)

DRIVER_FAKE_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "NAME = 'fake'\n"
    "FIXTURE = 'fake_session'\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fakedrv': '2.0'},\n"
    "            'lockfile_sha256': None}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'test_author': 'Fake driver text.'}\n"
    "\n"
    "\n"
    "class _Session:\n"
    "    def __init__(self, repo_root):\n"
    "        self.value = 'open'\n"
    "        self._log = Path(repo_root) / 'closed.log'\n"
    "\n"
    "    def close(self):\n"
    "        with open(self._log, 'a') as handle:\n"
    "            handle.write('closed\\n')\n"
    "\n"
    "\n"
    "def open_session(repo_root, work_dir):\n"
    "    return _Session(repo_root)\n"
)

EXPECTED_MESSAGE = (
    "asset_runner: 'other.txt' is not a declared asset (declared: data/table.txt)"
)

INNER_TEST_SOURCE = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_runs_asset_and_driver(asset_runner, fake_session):\n"
    "    assert asset_runner('data/table.txt')('b', []) == 2\n"
    "    assert fake_session.value == 'open'\n"
    "\n"
    "\n"
    "def test_undeclared_asset(asset_runner):\n"
    "    with pytest.raises(KeyError) as info:\n"
    "        asset_runner('other.txt')\n"
    "    assert info.value.args[0] == " + repr(EXPECTED_MESSAGE) + "\n"
)


def build_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "assets: [fake:data/table.txt]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nAny text.\n")

    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_fake.py").write_text(KIND_FAKE_SOURCE)

    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True)
    (driver_dir / "driver_fake.py").write_text(DRIVER_FAKE_SOURCE)

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def test_ac_runenv_004(tmp_path):
    repo_root = (tmp_path / "repo").resolve()
    repo_root.mkdir()
    build_corpus(repo_root)

    tests_dir = repo_root / "inner_tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_inner.py"
    test_file.write_text(INNER_TEST_SOURCE)

    env_obj = run_environment.prepare("comp-foo", repo_root)
    plugin_dir = None
    closed = False
    try:
        assert field(env_obj, "ok") is True, field(env_obj, "failure_message")
        interpreter = field(env_obj, "interpreter")
        plugin_dir = field(env_obj, "plugin_dir")
        assert plugin_dir is not None
        assert Path(plugin_dir).is_dir()

        run_env = dict(os.environ)
        run_env.pop("PYTEST_ADDOPTS", None)
        run_env.pop("PYTEST_PLUGINS", None)
        run_env["PYTHONPATH"] = str(plugin_dir)
        run_env.update(env_obj.env_for(repo_root / "gen" / "foo"))

        cmd = [str(interpreter), "-m", "pytest"]
        cmd += list(env_obj.pytest_args())
        cmd += ["-p", "no:cacheprovider", "-q", str(test_file)]
        result = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=run_env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert result.returncode == 0, result.stdout + "\n" + result.stderr

        log = repo_root / "closed.log"
        assert log.is_file()
        assert log.read_text().splitlines() == ["closed"]
    finally:
        env_obj.close()
        closed = True

    assert closed
    assert plugin_dir is not None
    assert not Path(plugin_dir).exists()