# hotdocs-criterion: sha256:86b33df32c1fa5d86fa7bf1a2ea92e0153cd7d5cbd0f1aac39ca05dfabc61663
"""AC-PROV-010: both manifest copies written by write_provenance are byte-identical."""

import json
from pathlib import Path

import provenance_writer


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


def _populated_inputs():
    h = "sha256:" + "a" * 64
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": h,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "def f():\n    return 1\n"},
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
            "component_id": "comp-foo",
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
            "mutation_survivors": [],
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
            "containment": None,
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
        "indirect_code": {"ledger-modeler": "sha256:" + "e" * 64},
        "testing_hash": "sha256:" + "f" * 64,
    }


def _write_code(repo_root):
    gen_dir = repo_root / "gen" / "foo"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "foo.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True, exist_ok=True)
    (test_dir / "test_ac_foo_001.py").write_text(
        "def test_x():\n    assert True\n", encoding="utf-8"
    )


def _assert_identical(repo_root):
    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file(), "gen/foo/.provenance.json was not written"
    assert ver_manifest.is_file(), "verification/foo/.provenance.json was not written"
    gen_bytes = gen_manifest.read_bytes()
    ver_bytes = ver_manifest.read_bytes()
    assert len(gen_bytes) > 0
    # Sanity: it is a JSON document.
    json.loads(gen_bytes.decode("utf-8"))
    assert gen_bytes == ver_bytes


def test_minimal_call_writes_byte_identical_copies(tmp_path):
    repo_root = Path(tmp_path)
    result = provenance_writer.write_provenance("comp-foo", _minimal_inputs(), repo_root)
    assert result is None
    _assert_identical(repo_root)


def test_populated_call_writes_byte_identical_copies(tmp_path):
    repo_root = Path(tmp_path)
    _write_code(repo_root)
    result = provenance_writer.write_provenance("comp-foo", _populated_inputs(), repo_root)
    assert result is None
    _assert_identical(repo_root)


def test_rewrite_keeps_copies_byte_identical(tmp_path):
    repo_root = Path(tmp_path)
    provenance_writer.write_provenance("comp-foo", _minimal_inputs(), repo_root)
    _assert_identical(repo_root)
    _write_code(repo_root)
    provenance_writer.write_provenance("comp-foo", _populated_inputs(), repo_root)
    _assert_identical(repo_root)