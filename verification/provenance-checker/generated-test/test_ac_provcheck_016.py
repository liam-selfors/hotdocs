# hotdocs-criterion: sha256:e078362f7dbb65e0bca2ff11aa99262b657acd10d8f9bc30d49e5829d9314485
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
PARTS = {"spec": "S", "dependency_code": "D"}
_MISSING = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def build_repo(repo_root, manifest_parts=_MISSING):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)

    py_provision = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    kind_python = write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(py_provision) + "\n",
    )

    definition = write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nA fixed definition for the fake kind.\n",
    )
    fake_provision = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    kind_fake = write(
        repo_root / "gen" / "kind-fake" / "kind_fake.py",
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(fake_provision) + "\n",
    )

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

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(kind_python),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(definition),
        "adapter_sha256": sha(kind_fake),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    expected_assets = [p_entry, fake_entry]

    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": dict(PARTS) if manifest_parts is _MISSING else manifest_parts,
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
        "assets": expected_assets,
        "drivers": [],
    }
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))
    return repo_root


def test_dependency_code_differs_when_only_dependency_code_changed(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {}, repo_root, {"spec": "S", "dependency_code": "D2"}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_spec_change_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {}, repo_root, {"spec": "S2", "dependency_code": "D2"}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_no_parts_given_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance("comp-foo", "H2", {}, repo_root, None)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_manifest_without_parts_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo", manifest_parts=None)
    result = provenance_checker.check_provenance(
        "comp-foo", "H2", {}, repo_root, {"spec": "S", "dependency_code": "D2"}
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_verifier_change_still_dependency_code_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo",
        "H2",
        {"verifier": "v@1"},
        repo_root,
        {"spec": "S", "dependency_code": "D2"},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "dependency code differs"


def test_generator_change_keeps_spec_bundle_hash_differs(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo",
        "H2",
        {"generator": "g@2"},
        repo_root,
        {"spec": "S", "dependency_code": "D2"},
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"


def test_matching_hash_hits_regardless_of_parts(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    result = provenance_checker.check_provenance(
        "comp-foo", "H", {}, repo_root, {"spec": "S", "dependency_code": "D2"}
    )
    assert field(result, "hit") is True
    assert field(result, "reason") is None