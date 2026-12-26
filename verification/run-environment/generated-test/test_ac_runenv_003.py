# hotdocs-criterion: sha256:9abd989d6cbe300309e7f58c294f77a47b160c86be53ad365430b4d5f426783c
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


def write_fake_driver(repo_root, ok):
    if ok:
        report = {
            "ok": True,
            "reason": "",
            "versions": {"fakedrv": "2.0"},
            "lockfile_sha256": None,
        }
    else:
        report = {
            "ok": False,
            "reason": "fake needs fakedrv >= 3",
            "versions": {},
            "lockfile_sha256": None,
        }
    lines = [
        "from pathlib import Path",
        "",
        "NAME = " + repr("fake"),
        "FIXTURE = " + repr("fake_session"),
        "",
        "",
        "def guidance():",
        "    return {" + repr("test_author") + ": " + repr("Fake driver text.") + "}",
        "",
        "",
        "def provision(repo_root):",
        "    return " + repr(report),
        "",
        "",
        "class _Session:",
        "    def __init__(self, repo_root):",
        "        self.value = " + repr("open"),
        "        self._repo_root = Path(repo_root)",
        "",
        "    def close(self):",
        "        with open(self._repo_root / " + repr("closed.log") + ", " + repr("a") + ") as f:",
        "            f.write(" + repr("closed\n") + ")",
        "",
        "",
        "def open_session(repo_root, work_dir):",
        "    return _Session(repo_root)",
        "",
    ]
    driver_dir = repo_root / "gen" / "driver-fake"
    driver_dir.mkdir(parents=True, exist_ok=True)
    path = driver_dir / "driver_fake.py"
    path.write_text("\n".join(lines))
    return path


def write_fake_kind(repo_root, ok):
    if ok:
        report = {
            "ok": True,
            "reason": "",
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
            "interpreter": None,
        }
    else:
        report = {
            "ok": False,
            "reason": "fake needs fakeprog >= 2",
            "versions": {},
            "lockfile_sha256": None,
            "interpreter": None,
        }
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "asset-kind-fake.md").write_text("# Fake kind\n\nAny text.\n")
    lines = [
        "from pathlib import Path",
        "",
        "KIND = " + repr("fake"),
        "",
        "",
        "class AssetError(Exception):",
        "    pass",
        "",
        "",
        "def layout_errors(asset_file):",
        "    return []",
        "",
        "",
        "def surface(asset_file):",
        "    return {" + repr("names") + ": []}",
        "",
        "",
        "def provision(repo_root):",
        "    return " + repr(report),
        "",
        "",
        "def guidance():",
        "    return {" + repr("generator") + ": " + repr("Fake generator text.")
        + ", " + repr("test_author") + ": " + repr("Fake kind text.") + "}",
        "",
        "",
        "def asset_runner(asset_file):",
        "    def run(entry, args):",
        "        prefix = entry + " + repr("="),
        "        for line in Path(asset_file).read_text().splitlines():",
        "            if line.startswith(prefix):",
        "                return int(line[len(prefix):])",
        "        raise AssetError(" + repr("no entry: ") + " + entry)",
        "    return run",
        "",
        "",
        "def strength_sites(asset_file):",
        "    return []",
        "",
        "",
        "def apply_site(asset_file, site):",
        "    return None",
        "",
    ]
    kind_dir = repo_root / "gen" / "kind-fake"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_fake.py").write_text("\n".join(lines))
    data_dir = repo_root / "gen" / "foo" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "table.txt").write_text("a=1\nb=2\n")


def test_fake_driver_provisioned_and_listed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component(repo_root, ["drivers: [fake]"])
    adapter = write_fake_driver(repo_root, ok=True)

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is True, field(env, "failure_message")
        assert field(env, "drivers") == [
            {
                "name": "fake",
                "definition_sha256": None,
                "adapter_sha256": sha256_of(adapter),
                "versions": {"fakedrv": "2.0"},
                "lockfile_sha256": None,
            }
        ]
    finally:
        env.close()


@pytest.mark.parametrize("case", ["unprovisioned-driver", "no-adapter", "unprovisioned-kind"])
def test_failing_driver_or_kind_ends_provisioning(tmp_path, case):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    if case == "unprovisioned-driver":
        write_component(repo_root, ["drivers: [fake]"])
        write_fake_driver(repo_root, ok=False)
        expected = "fake needs fakedrv >= 3"
    elif case == "no-adapter":
        write_component(repo_root, ["drivers: [nodrv]"])
        expected = "unknown test driver: nodrv"
    else:
        write_component(repo_root, ["assets: [fake:data/table.txt]", "drivers: [fake]"])
        write_fake_kind(repo_root, ok=False)
        write_fake_driver(repo_root, ok=True)
        expected = "fake needs fakeprog >= 2"

    env = run_environment.prepare("comp-foo", repo_root)
    try:
        assert field(env, "ok") is False
        assert field(env, "failure_message") == expected
    finally:
        env.close()