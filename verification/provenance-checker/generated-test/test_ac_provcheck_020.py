# hotdocs-criterion: sha256:bc5fade653b4799840379e9ebe25d3a895e65bf1fea698ff406c230162d267d7
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "H"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
        "    if os.path.isfile(_SIDE):\n"
        "        with open(_SIDE, encoding='utf-8') as fh:\n"
        "            data = json.load(fh)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile, 'interpreter': '/fake/python'}\n"
    )


def driver_source(drv_json):
    return (
        "import json\n"
        "\n"
        "NAME = 'fake'\n"
        "FIXTURE = 'fake_session'\n"
        "_SIDE = " + repr(str(drv_json)) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(_SIDE, encoding='utf-8') as fh:\n"
        "        data = json.load(fh)\n"
        "    return {'ok': True, 'reason': '', 'versions': data['versions'],\n"
        "            'lockfile_sha256': None}\n"
    )


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "drivers: [fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
)


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    side = tmp_path / "python_side.json"

    kp = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(kp, python_adapter_source(side))

    drv_json = repo_root / "fakedrv.json"
    write(drv_json, json.dumps({"versions": {"fakedrv": "2.0"}}))
    dp = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    write(dp, driver_source(drv_json))

    write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_file(kp),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha_file(dp),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return repo_root, side, dp, P, DR


def write_manifest(repo_root, assets, drivers=None, include_drivers=True):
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
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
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
        "code_files": {},
        "depends_on": [],
    }
    if include_drivers:
        manifest["drivers"] = drivers
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def set_python_versions(side, versions):
    write(side, json.dumps({"versions": versions}))


def check(repo_root):
    return provenance_checker.check_provenance("comp-foo", H, {}, repo_root)


def test_versions_differences_listed_in_order(tmp_path):
    repo_root, side, dp, P, DR = build(tmp_path)
    m_asset = dict(P, versions={"python": "3.12.4", "packages": {"a": "1.0", "b": "2.0"}})
    write_manifest(repo_root, [m_asset], [DR])
    set_python_versions(side, {"python": "3.12", "packages": {"b": "2.1", "c": "0.1"}})

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.12.4 -> 3.12",
    ]


def test_string_vs_object_packages_is_changed(tmp_path):
    repo_root, side, dp, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])
    set_python_versions(side, {"python": "3.12.4", "packages": {"pytest": "9.2.0"}})

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["python: packages changed"]


def test_driver_adapter_changed(tmp_path):
    repo_root, side, dp, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])
    with open(dp, "a", encoding="utf-8") as fh:
        fh.write("# a comment line\n")

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert field(result, "environment_changes") == ["fake: adapter changed"]


def test_nothing_changed_hits_with_no_changes(tmp_path):
    repo_root, side, dp, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], [DR])

    result = check(repo_root)

    assert field(result, "hit") is True
    assert field(result, "environment_changes") == []


def test_missing_drivers_field_is_drivers_differ_with_no_changes(tmp_path):
    repo_root, side, dp, P, DR = build(tmp_path)
    write_manifest(repo_root, [P], include_drivers=False)

    result = check(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"
    assert field(result, "environment_changes") == []