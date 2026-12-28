# hotdocs-criterion: sha256:5fbe425a8a125b66e5c062ddb3ed0ccca411430730134db35952644559f50261
"""AC-PROV-011: the written manifest is valid JSON whose top-level key set
matches the provenance manifest schema exactly (R-PROV-011)."""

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
    "depends_on",
    "indirect_code",
    "testing_hash",
}

COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _hash(ch):
    return "sha256:" + ch * 64


def _minimal_inputs():
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _populated_inputs():
    verification_report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a -> b"],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": _hash("a"),
                "versions": {"python": "3.14"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "containment": None,
        "overall": "pass",
    }
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": _hash("b"),
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": ["R-FOO-001"],
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
            "transcript": "never written",
            "unexpected_generation_field": "ignored",
        },
        "verification_report": verification_report,
        "license_scan_result": {
            "component_id": COMPONENT_ID,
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
            {
                "number": 1,
                "outcome": "verification_failed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": ["R-FOO-001"],
                "transcript_sha256": None,
            },
            {
                "number": 2,
                "outcome": "passed",
                "retry_feedback": ["R-FOO-001"],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            },
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": _hash("c"), "dependency_code": _hash("d")},
        "indirect_code": {"ledger-modeler": _hash("e")},
        "testing_hash": _hash("f"),
        "extra_input_key": "must never be written",
    }


def _manifest_paths(repo_root):
    return [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]


def _root_key_errors(errors):
    return [
        e
        for e in errors
        if isinstance(e, str)
        and (e.startswith("/: missing ") or e.startswith("/: unexpected ") or e.startswith("/: expected "))
    ]


@pytest.mark.parametrize("inputs_factory", [_minimal_inputs, _populated_inputs], ids=["minimal", "populated"])
def test_written_manifest_parses_and_key_set_matches_schema(tmp_path, asset_runner, inputs_factory):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs_factory(), repo_root)
    assert result is None

    run = asset_runner("schemas/manifest.schema.json")

    for path in _manifest_paths(repo_root):
        assert path.is_file(), "manifest not written at " + str(path)
        text = path.read_text(encoding="utf-8")

        # Parsing succeeds.
        manifest = json.loads(text)

        assert isinstance(manifest, dict)
        keys = set(manifest.keys())
        missing = EXPECTED_KEYS - keys
        extra = keys - EXPECTED_KEYS
        assert not missing, "missing keys: " + repr(sorted(missing))
        assert not extra, "extra keys: " + repr(sorted(extra))
        assert len(manifest) == len(EXPECTED_KEYS)

        # The schema itself agrees: no missing or unexpected top-level key.
        errors = run("validate", [manifest])
        assert isinstance(errors, list)
        assert _root_key_errors(errors) == []