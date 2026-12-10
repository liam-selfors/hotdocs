# hotdocs-criterion: sha256:bd093ef96fe4a2f9394e693bf9fdd07f42b2283fbe5503c48883d915c7d74a63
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
    "assets: [fake:data/table.txt]\n"
    "drivers: [fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
)

KIND_FAKE_SRC = (
    "from pathlib import Path\n"
    "\n"
    "KIND = " + repr("fake") + "\n"
    "\n"
    "\n"
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(asset_file):\n"
    "    return {" + repr("names") + ": []}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\n"
    "        " + repr("ok") + ": True,\n"
    "        " + repr("reason") + ": " + repr("") + ",\n"
    "        " + repr("versions") + ": {" + repr("fake") + ": " + repr("1.0") + "},\n"
    "        " + repr("lockfile_sha256") + ": None,\n"
    "        " + repr("interpreter") + ": None,\n"
    "    }\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("Fake generator text.")
    + ", " + repr("test_author") + ": " + repr("Fake kind text.") + "}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    asset_file = Path(asset_file)\n"
    "\n"
    "    def run(entry, args):\n"
    "        for line in asset_file.read_text().splitlines():\n"
    "            key, sep, value = line.partition(" + repr("=") + ")\n"
    "            if sep and key.strip() == entry:\n"
    "                return int(value.strip())\n"
    "        raise KeyError(entry)\n"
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

DRIVER_FAKE_SRC = (
    "from pathlib import Path\n"
    "\n"
    "NAME = " + repr("fake") + "\n"
    "FIXTURE = " + repr("fake_session") + "\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\n"
    "        " + repr("ok") + ": True,\n"
    "        " + repr("reason") + ": " + repr("") + ",\n"
    "        " + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "},\n"
    "        " + repr("lockfile_sha256") + ": None,\n"
    "    }\n"
    "\n"
    "\n"
    "class _Session:\n"
    "    def __init__(self, repo_root):\n"
    "        self.value = " + repr("open") + "\n"
    "        self._log = Path(repo_root) / " + repr("closed.log") + "\n"
    "\n"
    "    def close(self):\n"
    "        with open(self._log, " + repr("a") + ") as handle:\n"
    "            handle.write(" + repr("closed\n") + ")\n"
    "\n"
    "\n"
    "def open_session(repo_root, work_dir):\n"
    "    return _Session(repo_root)\n"
)

EXPECTED_MESSAGE = (
    "asset_runner: 'other.txt' is not a declared asset (declared: data/table.txt)"
)

INNER_TEST_SRC = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_runs_asset_and_driver(asset_runner, fake_session):\n"
    "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2\n"
    "    assert fake_session.value == " + repr("open") + "\n"
    "\n"
    "\n"
    "def test_undeclared_asset(asset_runner):\n"
    "    with pytest.raises(KeyError) as excinfo:\n"
    "        asset_runner(" + repr("other.txt") + ")\n"
    "    assert excinfo.value.args[0] == " + repr(EXPECTED_MESSAGE) + "\n"
)


def build_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)

    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind: fake\n\nA fake kind.\n")

    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_fake.py").write_text(KIND_FAKE_SRC)

    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True)
    (driver_dir / "driver_fake.py").write_text(DRIVER_FAKE_SRC)

    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def test_ac_runenv_004(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    inner_test = repo_root / "test_inner_runenv.py"
    inner_test.write_text(INNER_TEST_SRC)

    env_obj = run_environment.prepare("comp-foo", repo_root)
    plugin_dir = None
    try:
        assert field(env_obj, "ok") is True, field(env_obj, "failure_message")
        interpreter = field(env_obj, "interpreter")
        plugin_dir = field(env_obj, "plugin_dir")
        assert interpreter
        assert plugin_dir
        assert Path(plugin_dir).is_dir()

        run_env = dict(os.environ)
        run_env.pop("PYTEST_ADDOPTS", None)
        run_env["PYTHONPATH"] = str(plugin_dir)
        run_env["PYTHONDONTWRITEBYTECODE"] = "1"
        run_env.update(env_obj.env_for(repo_root / "gen" / "foo"))

        cmd = (
            [str(interpreter), "-m", "pytest"]
            + list(env_obj.pytest_args())
            + ["-p", "no:cacheprovider", str(inner_test)]
        )
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=run_env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        output = proc.stdout + "\n" + proc.stderr
        assert proc.returncode == 0, output

        closed_log = repo_root / "closed.log"
        assert closed_log.is_file(), output
        assert closed_log.read_text().splitlines() == ["closed"]
    finally:
        env_obj.close()

    assert not Path(plugin_dir).exists()