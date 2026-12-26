# hotdocs-criterion: sha256:6d54e06366cbedbc95aa64cc0529ff60b4abb767e2f191024b1b98ea2722031d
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

    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake kind\n\nAny text.\n")

    kind_src = (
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
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("fake") + ": " + repr("1.0") + "}, "
        + repr("lockfile_sha256") + ": None, " + repr("interpreter") + ": None}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("Fake generator text.") + ", "
        + repr("test_author") + ": " + repr("Fake test author text.") + "}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    asset_file = Path(asset_file)\n"
        "\n"
        "    def run(entry, args):\n"
        "        prefix = entry + " + repr("=") + "\n"
        "        for line in asset_file.read_text().splitlines():\n"
        "            if line.startswith(prefix):\n"
        "                return int(line[len(prefix):])\n"
        "        raise AssetError(" + repr("no entry ") + " + repr(entry))\n"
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
        "NAME = " + repr("fake") + "\n"
        "FIXTURE = " + repr("fake_session") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("fakedrv") + ": " + repr("2.0") + "}, "
        + repr("lockfile_sha256") + ": None}\n"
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
    write(repo_root / "gen" / "driver-fake" / "driver_fake.py", driver_src)

    write(repo_root / "gen" / "foo" / "data" / "table.txt", "a=1\nb=2\n")


def build_test_file(repo_root):
    expected_message = "asset_runner: 'other.txt' is not a declared asset (declared: data/table.txt)"
    src = (
        "import pytest\n"
        "\n"
        "\n"
        "def test_runner_and_session(asset_runner, fake_session):\n"
        "    assert asset_runner(" + repr("data/table.txt") + ")(" + repr("b") + ", []) == 2\n"
        "    assert fake_session.value == " + repr("open") + "\n"
        "\n"
        "\n"
        "def test_undeclared_asset(asset_runner):\n"
        "    with pytest.raises(KeyError) as excinfo:\n"
        "        asset_runner(" + repr("other.txt") + ")\n"
        "    assert excinfo.value.args[0] == " + repr(expected_message) + "\n"
    )
    path = repo_root / "test_inner_runenv.py"
    write(path, src)
    return path


def test_ac_runenv_004(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    test_file = build_test_file(repo_root)

    env_obj = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env_obj, "ok") is True, field(env_obj, "failure_message")
        plugin_dir = field(env_obj, "plugin_dir")
        assert plugin_dir is not None
        interpreter = field(env_obj, "interpreter")
        assert interpreter

        env = dict(os.environ)
        env.pop("PYTEST_ADDOPTS", None)
        env["PYTHONPATH"] = str(plugin_dir)
        extra = env_obj.env_for(repo_root / "gen" / "foo")
        for key, value in extra.items():
            env[key] = value

        cmd = [str(interpreter), "-m", "pytest"] + list(env_obj.pytest_args()) + [
            "-p",
            "no:cacheprovider",
            "-q",
            str(test_file),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr

        closed_log = repo_root / "closed.log"
        assert closed_log.is_file()
        assert closed_log.read_text().splitlines() == ["closed"]
    finally:
        env_obj.close()

    assert not Path(plugin_dir).exists()