# hotdocs-criterion: sha256:2fca11a9775ad0c11b3afa0d43b59ee14a7886cb06ed5c7247ada42af3b45f82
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
        "owners: [pipeline-team]\n"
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
        "# Fake kind\n\nA fake asset kind for tests.\n",
    )
    write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        "from pathlib import Path\n"
        "\n"
        "KIND = " + repr("fake") + "\n"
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
        "    return {" + repr("names") + ": []}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
        + ", " + repr("versions") + ": {" + repr("fake") + ": " + repr("1.0") + "}, "
        + repr("lockfile_sha256") + ": None, " + repr("interpreter") + ": None}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("Fake generator text.") + ", "
        + repr("test_author") + ": " + repr("Fake test author text.") + "}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            prefix = entry + " + repr("=") + "\n"
        "            if line.startswith(prefix):\n"
        "                return int(line[len(prefix):].strip())\n"
        "        raise AssetError(" + repr("no such entry: ") + " + entry)\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n",
    )
    write(
        repo_root / "gen" / "driver-fake" / "driver_fake.py",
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
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("")
        + ", " + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
        + repr("lockfile_sha256") + ": None}\n"
        "\n"
        "\n"
        "class Session:\n"
        "    def __init__(self, repo_root):\n"
        "        self.repo_root = Path(repo_root)\n"
        "        self.value = " + repr("open") + "\n"
        "\n"
        "    def close(self):\n"
        "        with open(self.repo_root / " + repr("closed.log") + ", " + repr("a") + ") as handle:\n"
        "            handle.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return Session(repo_root)\n",
    )
    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")


def test_ac_runenv_004(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    test_file = repo_root / "inner_tests" / "test_inner_runenv.py"
    message = "asset_runner: 'other.txt' is not a declared asset (declared: data/table.txt)"
    write(
        test_file,
        "import pytest\n"
        "\n"
        "\n"
        "def test_runner_and_session(asset_runner, fake_session):\n"
        "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2\n"
        "    assert fake_session.value == " + repr("open") + "\n"
        "\n"
        "\n"
        "def test_undeclared_asset(asset_runner):\n"
        "    with pytest.raises(KeyError) as info:\n"
        "        asset_runner(" + repr("other.txt") + ")\n"
        "    assert info.value.args[0] == " + repr(message) + "\n",
    )

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        interpreter = field(env, "interpreter")
        plugin_dir = field(env, "plugin_dir")
        assert interpreter
        assert plugin_dir

        run_env = dict(os.environ)
        run_env.update(env.env_for(repo_root / "gen" / "foo"))
        run_env["PYTHONPATH"] = str(plugin_dir)

        command = [str(interpreter), "-m", "pytest", "-q"] + list(env.pytest_args()) + [str(test_file)]
        proc = subprocess.run(
            command,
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

        env.close()
        assert not Path(plugin_dir).exists()
    finally:
        env.close()