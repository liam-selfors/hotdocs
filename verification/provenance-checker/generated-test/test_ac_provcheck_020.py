# hotdocs-criterion: sha256:61b79f61bf7721f9854359e803df3da9a261a50fa7889cd3dc2c5e260e593ab4
"""AC-PROVCHECK-020: check_provenance's environment_changes (R-PROVCHECK-014)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_source(side_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_SIDE = " + repr(str(side_path)) + "\n"
        "_PK = " + repr(PK) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {'python': '3.12.4', 'packages': _PK}\n"
        "    lockfile = None\n"
        "    if os.path.exists(_SIDE):\n"
        "        with open(_SIDE) as f:\n"
        "            data = json.load(f)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile, 'interpreter': '/fake/python'}\n"
    )


DRIVER_SOURCE = (
    "import json\n"
    "import os\n"
    "\n"
    "NAME = 'fake'\n"
    "FIXTURE = 'fake_session'\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    with open(os.path.join(str(repo_root), 'fakedrv.json')) as f:\n"
    "        data = json.load(f)\n"
    "    return {'ok': True, 'reason': '', 'versions': data['versions'],\n"
    "            'lockfile_sha256': None}\n"
)


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "drivers: [fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
)


def build(tmp_path):
    repo_root = tmp_path / "repo"
    side_dir = tmp_path / "side"
    repo_root.mkdir()
    side_dir.mkdir()
    side = side_dir / "python_side.json"

    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    py_file = py_dir / "kind_python.py"
    py_file.write_text(python_adapter_source(side))

    drv_dir = repo_root / "gen" / "driver-fake"
    drv_dir.mkdir(parents=True)
    drv_file = drv_dir / "driver_fake.py"
    drv_file.write_text(DRIVER_SOURCE)
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.0"}}))

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD)

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_file(py_file),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha_file(drv_file),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return repo_root, side, drv_file, P, DR


def write_manifest(repo_root, assets, drivers=None, include_drivers=True):
    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
    }
    if include_drivers:
        manifest["drivers"] = drivers
    out = repo_root / "gen" / "foo"
    out.mkdir(parents=True, exist_ok=True)
    (out / ".provenance.json").write_text(json.dumps(manifest))


def run(repo_root):
    return provenance_checker.check_provenance("comp-foo", H, {}, repo_root)


def test_package_objects_and_string_versions_are_listed(tmp_path):
    repo_root, side, _drv, P, DR = build(tmp_path)
    old = dict(P, versions={"python": "3.12.4", "packages": {"a": "1.0", "b": "2.0"}})
    write_manifest(repo_root, [old], [DR])
    side.write_text(json.dumps(
        {"versions": {"python": "3.12", "packages": {"b": "2.1", "c": "0.1"}}}))

    result = run(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.12.4 -> 3.12",
    ]


def test_hash_versus_object_is_packages_changed(tmp_path):
    repo_root, side, _drv, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])
    side.write_text(json.dumps(
        {"versions": {"python": "3.12.4", "packages": {"pytest": "9.2.0"}}}))

    result = run(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["python: packages changed"]


def test_driver_adapter_change_is_listed(tmp_path):
    repo_root, _side, drv_file, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])
    with open(drv_file, "a") as f:
        f.write("# a comment line\n")

    result = run(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["fake: adapter changed"]


def test_nothing_changed_is_a_hit_with_no_changes(tmp_path):
    repo_root, _side, _drv, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])

    result = run(repo_root)

    assert field(result, "hit") is True
    assert field(result, "environment_changes") == []


def test_manifest_without_drivers_is_drivers_differ_with_no_changes(tmp_path):
    repo_root, _side, _drv, P, _DR = build(tmp_path)
    write_manifest(repo_root, [P], include_drivers=False)

    result = run(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"
    assert field(result, "environment_changes") == []