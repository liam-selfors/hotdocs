# hotdocs-criterion: sha256:5a8037d668c2556479786b1ee138408f448a3ce93c8802392d4ebb64722dd005
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_source(side_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = \"python\"\n"
        "_SIDE = " + repr(str(side_path)) + "\n"
        "_PK = " + repr(PK) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"generator\": \"\", \"test_author\": \"\"}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {\"python\": \"3.12.4\", \"packages\": _PK}\n"
        "    lockfile = None\n"
        "    if os.path.isfile(_SIDE):\n"
        "        with open(_SIDE) as fh:\n"
        "            data = json.load(fh)\n"
        "        if \"versions\" in data:\n"
        "            versions = data[\"versions\"]\n"
        "        if \"lockfile_sha256\" in data:\n"
        "            lockfile = data[\"lockfile_sha256\"]\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": versions,\n"
        "            \"lockfile_sha256\": lockfile, \"interpreter\": \"/fake/python\"}\n"
    )


def driver_adapter_source():
    return (
        "import json\n"
        "import os\n"
        "\n"
        "NAME = \"fake\"\n"
        "FIXTURE = \"fake_session\"\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(os.path.join(str(repo_root), \"fakedrv.json\")) as fh:\n"
        "        data = json.load(fh)\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": data[\"versions\"],\n"
        "            \"lockfile_sha256\": None}\n"
    )


def component_md():
    return (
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


def build_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    side_dir = tmp_path / "side"
    side_dir.mkdir(parents=True)
    side_path = side_dir / "python_versions.json"

    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    py_file = py_dir / "kind_python.py"
    py_file.write_text(python_adapter_source(side_path))

    drv_dir = repo_root / "gen" / "driver-fake"
    drv_dir.mkdir(parents=True)
    drv_file = drv_dir / "driver_fake.py"
    drv_file.write_text(driver_adapter_source())
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.0"}}))

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(component_md())

    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "verification" / "foo").mkdir(parents=True, exist_ok=True)

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(py_file),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(drv_file),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return repo_root, side_path, drv_file, P, DR


def write_manifest(repo_root, assets, drivers, include_drivers=True):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": drivers,
        "code_files": {},
    }
    if not include_drivers:
        del manifest["drivers"]
    text = json.dumps(manifest, indent=2)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(text)
    (repo_root / "verification" / "foo" / ".provenance.json").write_text(text)


def run_check(repo_root):
    return provenance_checker.check_provenance("comp-foo", H, {}, repo_root)


def test_versions_differences_are_listed_per_package_then_key(tmp_path):
    repo_root, side_path, drv_file, P, DR = build_fixture(tmp_path)
    manifest_p = dict(P, versions={"python": "3.12.4",
                                   "packages": {"a": "1.0", "b": "2.0"}})
    write_manifest(repo_root, [manifest_p], [DR])
    side_path.write_text(json.dumps({"versions": {
        "python": "3.12", "packages": {"b": "2.1", "c": "0.1"}}}))

    result = run_check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.12.4 -> 3.12",
    ]


def test_hash_versus_object_packages_is_reported_as_changed(tmp_path):
    repo_root, side_path, drv_file, P, DR = build_fixture(tmp_path)
    write_manifest(repo_root, [P], [DR])
    side_path.write_text(json.dumps({"versions": {
        "python": "3.12.4", "packages": {"pytest": "9.2.0"}}}))

    result = run_check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["python: packages changed"]


def test_driver_adapter_change_is_listed_by_driver_name(tmp_path):
    repo_root, side_path, drv_file, P, DR = build_fixture(tmp_path)
    write_manifest(repo_root, [P], [DR])
    with open(drv_file, "a") as fh:
        fh.write("# a comment line\n")

    result = run_check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["fake: adapter changed"]


def test_nothing_changed_is_a_hit_with_no_environment_changes(tmp_path):
    repo_root, side_path, drv_file, P, DR = build_fixture(tmp_path)
    write_manifest(repo_root, [P], [DR])

    result = run_check(repo_root)

    assert field(result, "hit") is True
    assert field(result, "environment_changes") == []


def test_manifest_without_drivers_is_drivers_differ_with_no_changes(tmp_path):
    repo_root, side_path, drv_file, P, DR = build_fixture(tmp_path)
    write_manifest(repo_root, [P], [DR], include_drivers=False)

    result = run_check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"
    assert field(result, "environment_changes") == []