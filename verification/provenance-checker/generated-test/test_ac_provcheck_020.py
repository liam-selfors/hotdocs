# hotdocs-criterion: sha256:6c34439b58f7ee9c54bd6d7587ad5723ef41e32dab974cec433c9a27e6272e68
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "0" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_python_adapter(repo_root, side_file):
    d = repo_root / "gen" / "kind-python"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_SIDE = " + repr(str(side_file)) + "\n"
        "_PK = " + repr(PK) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {'python': '3.12.4', 'packages': _PK}\n"
        "    lock = None\n"
        "    if os.path.exists(_SIDE):\n"
        "        with open(_SIDE) as f:\n"
        "            data = json.load(f)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lock = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lock, 'interpreter': '/fake/python'}\n"
    )
    path = d / "kind_python.py"
    path.write_text(src)
    return path


def write_driver(repo_root):
    d = repo_root / "gen" / "driver-fake"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "NAME = 'fake'\n"
        "FIXTURE = 'fake_session'\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    data = json.loads((Path(repo_root) / 'fakedrv.json').read_text())\n"
        "    return {'ok': True, 'reason': '', 'versions': data['versions'],\n"
        "            'lockfile_sha256': None}\n"
    )
    path = d / "driver_fake.py"
    path.write_text(src)
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.0"}}))
    return path


def write_component(repo_root):
    d = repo_root / "specs" / "components" / "foo"
    d.mkdir(parents=True, exist_ok=True)
    (d / "component.md").write_text(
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
    repo_root.mkdir()
    side_file = tmp_path / "python_side.json"
    py_path = write_python_adapter(repo_root, side_file)
    drv_path = write_driver(repo_root)
    write_component(repo_root)
    pa = sha_of(py_path)
    da = sha_of(drv_path)
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    dr_entry = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": da,
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return repo_root, side_file, drv_path, p_entry, dr_entry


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
    d = repo_root / "gen" / "foo"
    d.mkdir(parents=True, exist_ok=True)
    (d / ".provenance.json").write_text(json.dumps(manifest))


def set_python_versions(side_file, versions):
    side_file.write_text(json.dumps({"versions": versions}))


def check(repo_root):
    return provenance_checker.check_provenance("comp-foo", H, {}, repo_root)


def test_package_and_version_differences_listed(tmp_path):
    repo_root, side_file, _drv, p_entry, dr_entry = build(tmp_path)
    m_asset = dict(p_entry, versions={"python": "3.12.4",
                                      "packages": {"a": "1.0", "b": "2.0"}})
    write_manifest(repo_root, [m_asset], [dr_entry])
    set_python_versions(side_file, {"python": "3.12",
                                    "packages": {"b": "2.1", "c": "0.1"}})

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.12.4 -> 3.12",
    ]


def test_hash_versus_object_packages_is_changed(tmp_path):
    repo_root, side_file, _drv, p_entry, dr_entry = build(tmp_path)
    write_manifest(repo_root, [p_entry], [dr_entry])
    set_python_versions(side_file, {"python": "3.12.4",
                                    "packages": {"pytest": "9.2.0"}})

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: packages changed"]


def test_driver_adapter_changed(tmp_path):
    repo_root, side_file, drv_path, p_entry, dr_entry = build(tmp_path)
    write_manifest(repo_root, [p_entry], [dr_entry])
    set_python_versions(side_file, {"python": "3.12.4", "packages": PK})
    with open(drv_path, "a") as f:
        f.write("# a comment line\n")

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["fake: adapter changed"]


def test_nothing_changed_is_hit_with_no_changes(tmp_path):
    repo_root, _side, _drv, p_entry, dr_entry = build(tmp_path)
    write_manifest(repo_root, [p_entry], [dr_entry])

    result = check(repo_root)

    assert field(result, "hit") is True
    assert list(field(result, "environment_changes")) == []


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo_root, _side, _drv, p_entry, _dr = build(tmp_path)
    write_manifest(repo_root, [p_entry], include_drivers=False)

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"
    assert list(field(result, "environment_changes")) == []