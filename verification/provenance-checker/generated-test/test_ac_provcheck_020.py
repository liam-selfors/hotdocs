# hotdocs-criterion: sha256:1c3310d72ac2826704fffa2b0a57d2c2bf0a9b70e5a46d57603e448ad56a7630
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "c" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def license_scan():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_scan():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def python_adapter_source(side_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_SIDE = " + repr(str(side_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {'python': '3.12.4', 'packages': 'sha256:' + 'a' * 64}\n"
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


def driver_source():
    return (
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


def setup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    side = tmp_path / "side" / "pyversions.json"
    side.parent.mkdir(parents=True)

    py_adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(py_adapter, python_adapter_source(side))
    drv = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    write(drv, driver_source())
    write(repo_root / "fakedrv.json", json.dumps({"versions": {"fakedrv": "2.0"}}))

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha(drv),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return repo_root, side, drv, P, DR


def write_manifest(repo_root, assets, drivers, include_drivers=True):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": assets,
        "drivers": drivers,
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    if not include_drivers:
        del manifest["drivers"]
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def set_python_versions(side, versions):
    side.write_text(json.dumps({"versions": versions}))


def check(repo_root):
    return provenance_checker.check_provenance("comp-foo", H, {}, repo_root)


def test_package_and_version_differences_are_listed(tmp_path):
    repo_root, side, drv, P, DR = setup(tmp_path)
    manifest_p = dict(
        P, versions={"python": "3.12.4", "packages": {"a": "1.0", "b": "2.0"}}
    )
    write_manifest(repo_root, [manifest_p], [DR])
    set_python_versions(
        side, {"python": "3.12", "packages": {"b": "2.1", "c": "0.1"}}
    )

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.12.4 -> 3.12",
    ]


def test_hash_versus_object_is_changed(tmp_path):
    repo_root, side, drv, P, DR = setup(tmp_path)
    write_manifest(repo_root, [P], [DR])
    set_python_versions(side, {"python": "3.12.4", "packages": {"pytest": "9.2.0"}})

    result = check(repo_root)

    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["python: packages changed"]


def test_driver_adapter_changed(tmp_path):
    repo_root, side, drv, P, DR = setup(tmp_path)
    write_manifest(repo_root, [P], [DR])
    set_python_versions(side, {"python": "3.12.4", "packages": PK})
    with open(drv, "a") as f:
        f.write("# a comment\n")

    result = check(repo_root)

    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["fake: adapter changed"]


def test_nothing_changed_hits(tmp_path):
    repo_root, side, drv, P, DR = setup(tmp_path)
    write_manifest(repo_root, [P], [DR])

    result = check(repo_root)

    assert field(result, "hit") is True
    assert field(result, "environment_changes") == []


def test_no_drivers_field_is_drivers_differ(tmp_path):
    repo_root, side, drv, P, DR = setup(tmp_path)
    write_manifest(repo_root, [P], [DR], include_drivers=False)

    result = check(repo_root)

    assert field(result, "reason") == "drivers differ"
    assert field(result, "environment_changes") == []