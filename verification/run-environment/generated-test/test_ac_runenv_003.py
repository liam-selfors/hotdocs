# hotdocs-criterion: sha256:c9f1193c2e8351ad06b1bae95c41fbf0371fad083c1890b33a8d04cab13f0c4d
import hashlib
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DRIVER_KEYS = ["name", "definition_sha256", "adapter_sha256", "versions", "lockfile_sha256"]


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_component(repo_root, assets_line=None, drivers_line=None):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    if assets_line is not None:
        lines.append(assets_line)
    if drivers_line is not None:
        lines.append(drivers_line)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    path = repo_root / "specs" / "components" / "foo" / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_fake_driver(repo_root, provisioned=True):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakedrv >= 3", "versions": {}, "lockfile_sha256": None}
    closed_log = str(repo_root / "closed.log")
    src = (
        "from pathlib import Path\n"
        "\n"
        "NAME = " + repr("fake") + "\n"
        "FIXTURE = " + repr("fake_session") + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}\n"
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
    path = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")
    return path


def write_fake_kind(repo_root, provisioned=True):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}
    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    definition.parent.mkdir(parents=True, exist_ok=True)
    definition.write_text("# Fake kind\n\nA fake asset kind.\n", encoding="utf-8")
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
        "def provision(repo_root):\n"
        "    return " + repr(report) + "\n"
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
        "            if line.startswith(entry + " + repr("=") + "):\n"
        "                return int(line[len(entry) + 1:])\n"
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
    path = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")
    table = repo_root / "gen" / "foo" / "data" / "table.txt"
    table.parent.mkdir(parents=True, exist_ok=True)
    table.write_text("a=1\nb=2\n", encoding="utf-8")
    return path


def close_env(env):
    try:
        env.close()
    except AttributeError:
        pass


def test_provisioned_fake_driver_is_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, drivers_line="drivers: [fake]")
    adapter = write_fake_driver(repo_root, provisioned=True)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        drivers = field(env, "drivers")
        normalized = [{k: field(d, k) for k in DRIVER_KEYS} for d in drivers]
        assert normalized == [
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


def test_unprovisioned_fake_driver_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, drivers_line="drivers: [fake]")
    write_fake_driver(repo_root, provisioned=False)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakedrv >= 3"
    finally:
        close_env(env)


def test_driver_without_adapter_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, drivers_line="drivers: [nodrv]")

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "unknown test driver: nodrv"
    finally:
        close_env(env)


def test_unprovisioned_kind_fails_before_driver(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(
        repo_root,
        assets_line="assets: [fake:data/table.txt]",
        drivers_line="drivers: [fake]",
    )
    write_fake_kind(repo_root, provisioned=False)
    write_fake_driver(repo_root, provisioned=True)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == "fake needs fakeprog >= 2"
    finally:
        close_env(env)