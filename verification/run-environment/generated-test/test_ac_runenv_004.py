# hotdocs-criterion: sha256:64a5257796e1623c5e7837d3ff246a97de461e59d5fef19765507968b5d2b09c
import os
import subprocess
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "assets: [fake:data/table.txt]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Fake kind\n\nAny text.\n",
    )
    kind_src = (
        "from pathlib import Path\n"
        "\n"
        "KIND = 'fake'\n"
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
        "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, "
        "'lockfile_sha256': None, 'interpreter': None}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    path = Path(asset_file)\n"
        "\n"
        "    def run(entry, args):\n"
        "        for line in path.read_text().splitlines():\n"
        "            if line.startswith(entry + '='):\n"
        "                return int(line[len(entry) + 1:])\n"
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
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_src)
    driver_src = (
        "from pathlib import Path\n"
        "\n"
        "NAME = 'fake'\n"
        "FIXTURE = 'fake_session'\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'fakedrv': '2.0'}, "
        "'lockfile_sha256': None}\n"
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
    write(repo_root / "gen" / "driver-fake" / "driver_fake.py", driver_src)
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")


def inner_test_source():
    expected = (
        "asset_runner: 'other.txt' is not a declared asset "
        "(declared: data/table.txt)"
    )
    return (
        "import pytest\n"
        "\n"
        "\n"
        "def test_asset_and_driver(asset_runner, fake_session):\n"
        "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2\n"
        "    assert fake_session.value == " + repr("open") + "\n"
        "\n"
        "\n"
        "def test_undeclared_asset(asset_runner):\n"
        "    with pytest.raises(KeyError) as info:\n"
        "        asset_runner(" + repr("other.txt") + ")\n"
        "    assert info.value.args[0] == " + repr(expected) + "\n"
    )


def test_ac_runenv_004(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    test_file = repo_root / "inner_tests" / "test_inner_runenv.py"
    write(test_file, inner_test_source())

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        plugin_dir = field(env, "plugin_dir")
        assert plugin_dir
        interpreter = field(env, "interpreter")
        assert interpreter

        run_env = dict(os.environ)
        run_env["PYTHONPATH"] = str(plugin_dir)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))

        cmd = [interpreter, "-m", "pytest"] + list(env.pytest_args()) + [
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

        closed_log = repo_root / "closed.log"
        assert closed_log.is_file()
        assert closed_log.read_text().splitlines() == ["closed"]
    finally:
        env.close()

    assert not Path(plugin_dir).exists()