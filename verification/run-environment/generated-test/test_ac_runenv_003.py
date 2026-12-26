# hotdocs-criterion: sha256:7ed56479a9d9db34fb6fba62403999647ff12ada55249f949ee972e614643eda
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
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [test-team]",
        "sealed: true",
        "source_path: legacy/foo/",
    ]
    lines.extend(extra_lines)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    (comp_dir / "component.md").write_text("\n".join(lines))


def write_fake_driver(repo_root, provisioned):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakedrv >= 3", "versions": {}, "lockfile_sha256": None}
    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "from pathlib import Path",
        "",
        "NAME = " + repr("fake"),
        "FIXTURE = " + repr("fake_session"),
        "",
        "",
        "def guidance():",
        "    return " + repr({"test_author": "Fake driver text."}),
        "",
        "",
        "def provision(repo_root):",
        "    return " + repr(report),
        "",
        "",
        "class _Session:",
        "    def __init__(self, repo_root):",
        "        self.value = " + repr("open"),
        "        self._log = Path(repo_root) / " + repr("closed.log"),
        "",
        "    def close(self):",
        "        with open(self._log, " + repr("a") + ") as f:",
        "            f.write(" + repr("closed\n") + ")",
        "",
        "",
        "def open_session(repo_root, work_dir):",
        "    return _Session(repo_root)",
        "",
    ]
    path = driver_dir / "driver_fake.py"
    path.write_text("\n".join(lines))
    return path


def write_fake_kind(repo_root, provisioned):
    if provisioned:
        report = {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}
    else:
        report = {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nA fake asset kind for tests.\n")
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "from pathlib import Path",
        "",
        "KIND = " + repr("fake"),
        "",
        "",
        "def asset_runner(asset_file):",
        "    def run(entry, args):",
        "        for line in Path(asset_file).read_text().splitlines():",
        "            if line.startswith(entry + " + repr("=") + "):",
        "                return int(line[len(entry) + 1:])",
        "        raise KeyError(entry)",
        "    return run",
        "",
        "",
        "def provision(repo_root):",
        "    return " + repr(report),
        "",
    ]
    (kind_dir / "kind_fake.py").write_text("\n".join(lines))
    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def normalize_driver(entry):
    return {
        "name": field(entry, "name"),
        "definition_sha256": field(entry, "definition_sha256"),
        "adapter_sha256": field(entry, "adapter_sha256"),
        "versions": dict(field(entry, "versions")),
        "lockfile_sha256": field(entry, "lockfile_sha256"),
    }


def test_provisioned_fake_driver_is_listed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["drivers: [fake]"])
    adapter_path = write_fake_driver(repo_root, provisioned=True)
    expected_hash = sha256_of(adapter_path)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        drivers = [normalize_driver(d) for d in field(env, "drivers")]
        assert drivers == [
            {
                "name": "fake",
                "definition_sha256": None,
                "adapter_sha256": expected_hash,
                "versions": {"fakedrv": "2.0"},
                "lockfile_sha256": None,
            }
        ]
    finally:
        env.close()


def _setup_unprovisioned_driver(repo_root):
    write_component(repo_root, ["drivers: [fake]"])
    write_fake_driver(repo_root, provisioned=False)


def _setup_unknown_driver(repo_root):
    write_component(repo_root, ["drivers: [nodrv]"])


def _setup_unprovisioned_kind(repo_root):
    write_component(repo_root, ["assets: [fake:data/table.txt]", "drivers: [fake]"])
    write_fake_kind(repo_root, provisioned=False)
    write_fake_driver(repo_root, provisioned=True)


@pytest.mark.parametrize(
    "setup, expected_message",
    [
        (_setup_unprovisioned_driver, "fake needs fakedrv >= 3"),
        (_setup_unknown_driver, "unknown test driver: nodrv"),
        (_setup_unprovisioned_kind, "fake needs fakeprog >= 2"),
    ],
    ids=["unprovisioned-driver", "unknown-driver", "unprovisioned-kind"],
)
def test_failed_provisioning_ends_prepare(tmp_path, setup, expected_message):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    setup(repo_root)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == expected_message
    finally:
        env.close()