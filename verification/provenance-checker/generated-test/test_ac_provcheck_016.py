# hotdocs-criterion: sha256:5fd4835d61b823b9fedeb602555ed5b2ab0aff0f4b27b8b8ea50d7ce7ad5625c
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_adapters(repo_root):
    python_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_src)

    write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition for the fake kind.\n",
    )
    fake_src = (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
    )
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_src)


def plant_component(repo_root):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


def expected_assets(repo_root):
    pa = sha(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": d,
        "adapter_sha256": a,
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return [p_entry, fake_entry]


def write_manifest(repo_root, spec_bundle_parts):
    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": spec_bundle_parts,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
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
        "assets": expected_assets(repo_root),
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build_fixture(repo_root, spec_bundle_parts=None, with_parts=True):
    repo_root = Path(repo_root)
    plant_adapters(repo_root)
    plant_component(repo_root)
    if with_parts:
        parts = {"spec": "S", "dependency_code": "D"} if spec_bundle_parts is None else spec_bundle_parts
    else:
        parts = None
    write_manifest(repo_root, parts)
    return repo_root


def test_dependency_code_only_differs_is_dependency_code_differs(tmp_path):
    repo_root = build_fixture(tmp_path)
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {}, repo_root, {"spec": "S", "dependency_code": "D2"}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


@pytest.mark.parametrize(
    "manifest_has_parts, given_parts",
    [
        (True, {"spec": "S2", "dependency_code": "D2"}),
        (True, None),
        (False, {"spec": "S", "dependency_code": "D2"}),
    ],
    ids=["spec-differs", "no-parts-given", "manifest-has-no-parts"],
)
def test_otherwise_spec_bundle_hash_differs(tmp_path, manifest_has_parts, given_parts):
    repo_root = build_fixture(tmp_path, with_parts=manifest_has_parts)
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {}, repo_root, given_parts
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_verifier_change_still_dependency_code_differs(tmp_path):
    repo_root = build_fixture(tmp_path)
    result = provenance_checker.check_provenance(
        "comp-foo",
        "H2",
        {"verifier": "v@1"},
        repo_root,
        {"spec": "S", "dependency_code": "D2"},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_generator_change_is_spec_bundle_hash_differs(tmp_path):
    repo_root = build_fixture(tmp_path)
    result = provenance_checker.check_provenance(
        "comp-foo",
        "H2",
        {"generator": "g@2"},
        repo_root,
        {"spec": "S", "dependency_code": "D2"},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_matching_hash_hits_despite_parts(tmp_path):
    repo_root = build_fixture(tmp_path)
    result = provenance_checker.check_provenance(
        "comp-foo", "H", {}, repo_root, {"spec": "S", "dependency_code": "D2"}
    )
    assert field(result, "hit") is True