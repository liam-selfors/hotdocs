# hotdocs-criterion: sha256:c6e30379e822fbffb3e68f013720d03123146075774a7137b082bd914ebbdf32
import json
from pathlib import Path

import pytest

import provenance_writer


EXPECTED_KEYS = {
    "spec_bundle_hash",
    "spec_bundle_parts",
    "model_pin",
    "prompt_version",
    "retry_feedback",
    "generation",
    "attempts",
    "attempt_history",
    "pipeline_version",
    "gate_versions",
    "provenance_hit",
    "generated_at",
    "verification_run_id",
    "verification_report",
    "license_scan",
    "secret_scan",
    "assets",
    "drivers",
    "code_files",
}


def _minimal_inputs(component_id):
    return {
        "component_id": component_id,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _full_inputs(component_id):
    spec_hash = "sha256:" + "a" * 64
    dep_hash = "sha256:" + "b" * 64
    adapter_hash = "sha256:" + "c" * 64
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": spec_hash,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": ["R-FOO-003"],
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
            "transcript": "never written",
            "extra_generation_field": "ignored",
        },
        "verification_report": {
            "component_id": component_id,
            "criteria": [
                {"id": "AC-FOO-001", "covers": "R-FOO-001",
                 "kind": "compiled", "result": "pass"},
            ],
            "requirement_results": {"R-FOO-001": "pass"},
            "interface_drift": False,
            "interface_drift_findings": [],
            "mutation_score": 0.9,
            "mutation_error": None,
            "mutation_threshold": 0.8,
            "mutation_mutants": 10,
            "mutation_killed": 9,
            "mutation_survivors": [],
            "assets": [
                {"kind": "python", "path": ".", "definition_sha256": None,
                 "adapter_sha256": adapter_hash, "versions": {"python": "3.12.4"},
                 "lockfile_sha256": None},
            ],
            "drivers": [],
            "overall": "pass",
        },
        "license_scan_result": {
            "component_id": component_id,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False,
            "reason": "no-reference-corpus",
            "similarity_score": None,
            "block_threshold": None,
            "blocked": False,
            "matches": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "secret_scan_result": {
            "scope": "full",
            "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "digests": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [
            {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
             "error_category": None, "failed_requirements": ["R-FOO-003"],
             "transcript_sha256": None},
            {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-003"],
             "error_category": None, "failed_requirements": [],
             "transcript_sha256": None},
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": spec_hash, "dependency_code": dep_hash},
        "unrelated_input_key": "ignored",
    }


def _manifest_paths(repo_root, slug):
    return [
        repo_root / "gen" / slug / ".provenance.json",
        repo_root / "verification" / slug / ".provenance.json",
    ]


def _assert_valid_json_with_exact_keys(path):
    assert path.is_file(), "manifest not written at " + str(path)
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:  # pragma: no cover - failure path
        pytest.fail("manifest at " + str(path) + " is not valid JSON: " + str(exc))
    assert isinstance(data, dict), "manifest top level is not a JSON object"
    keys = set(data.keys())
    missing = EXPECTED_KEYS - keys
    extra = keys - EXPECTED_KEYS
    assert not missing, "missing keys: " + repr(sorted(missing))
    assert not extra, "unexpected keys: " + repr(sorted(extra))
    assert len(data) == len(EXPECTED_KEYS)


def test_minimal_call_manifest_is_valid_json_with_exact_keys(tmp_path):
    repo_root = Path(tmp_path)
    provenance_writer.write_provenance("comp-foo", _minimal_inputs("comp-foo"), repo_root)
    for path in _manifest_paths(repo_root, "foo"):
        _assert_valid_json_with_exact_keys(path)


def test_full_call_manifest_is_valid_json_with_exact_keys(tmp_path):
    repo_root = Path(tmp_path)
    provenance_writer.write_provenance("comp-foo", _full_inputs("comp-foo"), repo_root)
    for path in _manifest_paths(repo_root, "foo"):
        _assert_valid_json_with_exact_keys(path)