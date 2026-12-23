# hotdocs-criterion: sha256:a3432f8ad096722576360ec8bed6bf7c6c3fe9231cce4a13e8beb381b5d9c34d
"""AC-PROV-001 (covers R-PROV-001): the written manifest's top-level keys
exactly match interface/data/provenancemanifest.md's keys, no extra keys,
no missing ones."""

import json

import provenance_writer


EXPECTED_TOP_LEVEL_KEYS = {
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
    "depends_on",
}


def _hash(ch):
    return "sha256:" + ch * 64


def _complete_inputs():
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": _hash("a"),
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "def run():\n    return 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-003"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        # A field the manifest never writes: must not leak into it.
        "extra_generation_field": "ignored",
    }
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": _hash("b"),
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }
    license_scan_result = {
        "component_id": "comp-foo",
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
    }
    secret_scan_result = {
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
    }
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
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
        "spec_bundle_parts": {"spec": _hash("c"), "dependency_code": _hash("d")},
        # An input key the manifest never writes: must not leak into it.
        "unrelated_input": "ignored",
    }


def test_ac_prov_001_manifest_top_level_keys_exactly_match(tmp_path):
    repo_root = tmp_path

    result = provenance_writer.write_provenance("comp-foo", _complete_inputs(), repo_root)
    assert result is None

    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    verification_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert verification_manifest.is_file()

    for path in (gen_manifest, verification_manifest):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(manifest, dict)
        keys = set(manifest.keys())
        extra = keys - EXPECTED_TOP_LEVEL_KEYS
        missing = EXPECTED_TOP_LEVEL_KEYS - keys
        assert not extra, "unexpected top-level keys in " + str(path) + ": " + repr(sorted(extra))
        assert not missing, "missing top-level keys in " + str(path) + ": " + repr(sorted(missing))
        assert len(manifest) == len(EXPECTED_TOP_LEVEL_KEYS)