# hotdocs-criterion: sha256:1b07c27d19fac956e34d9b69027e6f4116382e44d5123e81e0d7fc191ff88569
import hashlib
from pathlib import Path

import pytest

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_component(repo_root, extra_lines):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
    )
    for line in extra_lines:
        text += line + "\n"
    text += "---\n\n# Foo\n"
    (comp_dir / "component.md").write_text(text)


def write_fake_driver(repo_root, provisioned):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fakedrv": "2.0"},
                  "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakedrv >= 3",
                  "versions": {}, "lockfile_sha256": None}
    drv_dir = repo_root / "gen" / "driver-fake"
    drv_dir.mkdir(parents=True, exist_ok=True)
    src = (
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
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "class _Session:\n"
        "    value = " + repr("open") + "\n"
        "\n"
        "    def __init__(self, repo_root):\n"
        "        self._root = Path(repo_root)\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._root / " + repr("closed.log") + ", " + repr("a") + ") as f:\n"
        "            f.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    path = drv_dir / "driver_fake.py"
    path.write_text(src)
    return path


def write_fake_kind(repo_root, provisioned):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fake": "1.0"},
                  "lockfile_sha256": None, "interpreter": None}
    else:
        report = {"ok": False, "reason": "fake needs fakeprog >= 2",
                  "versions": {}, "lockfile_sha256": None, "interpreter": None}
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nA fake kind.\n")
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    src = (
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
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("Fake generator text.") + ", "
        + repr("test_author") + ": " + repr("Fake test text.") + "}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        prefix = entry + " + repr("=") + "\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(prefix):\n"
        "                return int(line[len(prefix):])\n"
        "        raise AssetError(" + repr("no such entry") + ")\n"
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
    (kind_dir / "kind_fake.py").write_text(src)
    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def close_env(env):
    close = getattr(env, "close", None)
    if callable(close):
        close()


def driver_entry_as_dict(entry):
    return {
        "name": field(entry, "name"),
        "definition_sha256": field(entry, "definition_sha256"),
        "adapter_sha256": field(entry, "adapter_sha256"),
        "versions": dict(field(entry, "versions")),
        "lockfile_sha256": field(entry, "lockfile_sha256"),
    }


def test_provisioned_fake_driver_is_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["drivers: [fake]"])
    adapter = write_fake_driver(repo_root, provisioned=True)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        drivers = [driver_entry_as_dict(d) for d in field(env, "drivers")]
        assert drivers == [{
            "name": "fake",
            "definition_sha256": None,
            "adapter_sha256": sha256_of(adapter),
            "versions": {"fakedrv": "2.0"},
            "lockfile_sha256": None,
        }]
    finally:
        close_env(env)


@pytest.mark.parametrize("case", ["unprovisioned_driver", "no_adapter", "unprovisioned_kind"])
def test_failing_environment_ends_provisioning(tmp_path, case):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    if case == "unprovisioned_driver":
        write_component(repo_root, ["drivers: [fake]"])
        write_fake_driver(repo_root, provisioned=False)
        expected = "fake needs fakedrv >= 3"
    elif case == "no_adapter":
        write_component(repo_root, ["drivers: [nodrv]"])
        expected = "unknown test driver: nodrv"
    else:
        write_component(repo_root, ["assets: [fake:data/table.txt]", "drivers: [fake]"])
        write_fake_kind(repo_root, provisioned=False)
        write_fake_driver(repo_root, provisioned=True)
        expected = "fake needs fakeprog >= 2"

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == expected
    finally:
        close_env(env)