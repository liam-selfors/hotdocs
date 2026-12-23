# hotdocs-criterion: sha256:d9efc11307490a9906ef1de544ae88f84135ed1e971827810007f008305f759d
import json

import provenance_writer


A = {
    "number": 1,
    "outcome": "passed",
    "retry_feedback": [],
    "error_category": None,
    "failed_requirements": [],
    "transcript_sha256": None,
}

S = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:a",
    "versions": {"python": "3.14"},
    "lockfile_sha256": None,
}

D = {
    "name": "browser",
    "definition_sha256": None,
    "adapter_sha256": "sha256:b",
    "versions": {},
    "lockfile_sha256": None,
}


def _read_manifest(path):
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_minimal_call_manifest_validates(asset_runner, tmp_path):
    run = asset_runner("schemas/manifest.schema.json")
    inputs = {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }
    provenance_writer.write_provenance("comp-foo", inputs, tmp_path)

    manifest = _read_manifest(tmp_path / "gen" / "foo" / ".provenance.json")
    assert run("validate", [manifest]) == []


def test_full_call_both_manifests_validate(asset_runner, tmp_path):
    run = asset_runner("schemas/manifest.schema.json")
    inputs = {
        "component_id": "comp-foo",
        "generation_result": {
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
            "retry_feedback": ["R-FOO-001"],
            "files": {"foo.py": "x = 1\n"},
            "mode": "agentic",
            "transcript_sha256": "sha256:t",
            "turns": 3,
            "tool_calls": 2,
            "isolation": "container",
        },
        "verification_report": {
            "overall": "pass",
            "assets": [S],
            "drivers": [D],
        },
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": True,
        "attempts": 2,
        "attempt_history": [A],
        "gate_versions": {"generator": "g"},
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    }
    provenance_writer.write_provenance("comp-foo", inputs, tmp_path)

    for path in (
        tmp_path / "gen" / "foo" / ".provenance.json",
        tmp_path / "verification" / "foo" / ".provenance.json",
    ):
        manifest = _read_manifest(path)
        assert run("validate", [manifest]) == [], str(path)