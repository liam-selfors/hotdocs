# hotdocs-criterion: sha256:30cc43c13f5ae1fee08dc5b7b5a22d43a378fd029aaffdb21fb5ece84893a492
import hashlib
from pathlib import Path

import pytest

import run_environment


DRIVER_KEYS = ["name", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_entry(entry):
    return {key: field(entry, key) for key in DRIVER_KEYS}


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_component(repo_root, extra_lines):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    (comp_dir / "component.md").write_text("\n".join(lines))


def write_fake_driver(repo_root, provisioned=True):
    d = repo_root / "gen" / "driver-fake"
    d.mkdir(parents=True, exist_ok=True)
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakedrv >= 3", "versions": {}, "lockfile_sha256": None}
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
        "    def __init__(self, repo_root):\n"
        "        self.value = " + repr("open") + "\n"
        "        self._repo_root = Path(repo_root)\n"
        "\n"
        "    def close(self):\n"
        "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as fh:\n"
        "            fh.write(" + repr("closed\n") + ")\n"
        "\n"
        "\n"
        "def open_session(repo_root, work_dir):\n"
        "    return _Session(repo_root)\n"
    )
    path = d / "driver_fake.py"
    path.write_text(src)
    return path


def write_fake_kind(repo_root, provisioned=True):
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("Fake kind definition.\n")
    d = repo_root / "gen" / "kind-fake"
    d.mkdir(parents=True, exist_ok=True)
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}
    src = (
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
        "    report = dict(" + repr(report) + ")\n"
        "    report[" + repr("interpreter") + "] = None\n"
        "    return report\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("Fake generator text.") + ", "
        + repr("test_author") + ": " + repr("Fake test text.") + "}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + " + repr("=") + "):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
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
    (d / "kind_fake.py").write_text(src)
    data = repo_root / "gen" / "foo" / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "table.txt").write_text("a=1\nb=2\n")


def close_env(env):
    close = getattr(env, "close", None)
    if callable(close):
        close()


def test_fake_driver_provisioned_and_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["drivers: [fake]"])
    adapter = write_fake_driver(repo_root, provisioned=True)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        drivers = [as_entry(e) for e in field(env, "drivers")]
        assert drivers == [
            {
                "name": "fake",
                "definition_sha256": None,
                "adapter_sha256": sha(adapter),
                "versions": {"fakedrv": "2.0"},
                "lockfile_sha256": None,
            }
        ]
    finally:
        close_env(env)


@pytest.mark.parametrize("case", ["unprovisioned-driver", "no-adapter", "unprovisioned-kind"])
def test_driver_provisioning_failures(tmp_path, case):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    if case == "unprovisioned-driver":
        write_component(repo_root, ["drivers: [fake]"])
        write_fake_driver(repo_root, provisioned=False)
        expected = "fake needs fakedrv >= 3"
    elif case == "no-adapter":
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