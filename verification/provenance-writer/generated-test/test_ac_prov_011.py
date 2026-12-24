# hotdocs-criterion: sha256:5799190037eed20c3d0b24a101288e47607fe7547092728c3cca0b0fb348cda0
"""AC-PROV-011: a completed write_provenance call writes syntactically valid
JSON whose top-level key set matches the provenance manifest schema exactly
(R-PROV-011)."""

import json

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
    "depends_on",
}


def _sha(ch):
    return "sha256:" + ch * 64


def _minimal_inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _rich_inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": _sha("a"),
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
            "component_id": "comp-foo",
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
            "assets": [{
                "kind": "python", "path": ".", "definition_sha256": None,
                "adapter_sha256": _sha("b"), "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }],
            "drivers": [],
            "overall": "pass",
        },
        "license_scan_result": {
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
            {"number": 1, "outcome": "verification_failed",
             "retry_feedback": [], "error_category": None,
             "failed_requirements": ["R-FOO-003"], "transcript_sha256": None},
            {"number": 2, "outcome": "passed",
             "retry_feedback": ["R-FOO-003"], "error_category": None,
             "failed_requirements": [], "transcript_sha256": None},
        ],
        "gate_versions": {"compiler": "1.0.0",
                          "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": _sha("c"), "dependency_code": _sha("d")},
        "an_unknown_input_key": "must not be written",
    }


def _no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    assert len(keys) == len(set(keys)), "duplicate keys in object: " + repr(keys)
    return dict(pairs)


@pytest.mark.parametrize("make_inputs", [_minimal_inputs, _rich_inputs],
                         ids=["minimal", "populated"])
def test_ac_prov_011_written_file_is_json_with_exact_schema_keys(
        tmp_path, asset_runner, make_inputs):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    result = provenance_writer.write_provenance(
        "comp-foo", make_inputs(), repo_root)
    assert result is None

    run = asset_runner("schemas/manifest.schema.json")

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        text = path.read_text(encoding="utf-8")

        # Parsing succeeds (and no key is repeated in any object).
        manifest = json.loads(text, object_pairs_hook=_no_duplicates)

        assert isinstance(manifest, dict)
        keys = set(manifest.keys())
        missing = EXPECTED_KEYS - keys
        extra = keys - EXPECTED_KEYS
        assert not missing, "missing keys: " + repr(sorted(missing))
        assert not extra, "extra keys: " + repr(sorted(extra))
        assert keys == EXPECTED_KEYS

        # The schema itself agrees: no missing or unexpected key at the root.
        errors = run("validate", [manifest])
        root_key_errors = [
            e for e in errors
            if e.startswith("/: missing ") or e.startswith("/: unexpected ")
        ]
        assert root_key_errors == []