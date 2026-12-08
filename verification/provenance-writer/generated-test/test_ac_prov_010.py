# hotdocs-criterion: sha256:2fae2f1d361e634a181119183e7c9ebfef407a2072cc68d1609f8aec4ac28e7a
import json

import pytest

import provenance_writer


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
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:" + "a" * 64,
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
        },
        "verification_report": {
            "component_id": component_id,
            "criteria": [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            ],
            "requirement_results": {"R-FOO-001": "pass"},
            "interface_drift": False,
            "mutation_score": 0.92,
            "mutation_error": None,
            "assets": [
                {
                    "kind": "python",
                    "path": ".",
                    "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "b" * 64,
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None,
                }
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
            "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "verification_failed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": ["R-FOO-003"],
                "transcript_sha256": None,
            },
            {
                "number": 2,
                "outcome": "passed",
                "retry_feedback": ["R-FOO-003"],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            },
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "c" * 64, "dependency_code": "sha256:" + "d" * 64},
    }


@pytest.mark.parametrize(
    "build_inputs",
    [_minimal_inputs, _full_inputs],
    ids=["minimal-null-report", "full-with-report"],
)
def test_both_manifest_copies_are_byte_identical(tmp_path, build_inputs):
    component_id = "comp-foo"
    slug = "foo"
    repo_root = tmp_path

    provenance_writer.write_provenance(component_id, build_inputs(component_id), repo_root)

    gen_path = repo_root / "gen" / slug / ".provenance.json"
    ver_path = repo_root / "verification" / slug / ".provenance.json"

    assert gen_path.is_file(), "gen/<slug>/.provenance.json was not written"
    assert ver_path.is_file(), "verification/<slug>/.provenance.json was not written"

    gen_bytes = gen_path.read_bytes()
    ver_bytes = ver_path.read_bytes()

    assert len(gen_bytes) > 0
    assert gen_bytes == ver_bytes

    # Both are the same, valid JSON document.
    assert json.loads(gen_bytes.decode("utf-8")) == json.loads(ver_bytes.decode("utf-8"))