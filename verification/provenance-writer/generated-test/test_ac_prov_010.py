# hotdocs-criterion: sha256:8ea4c7477cd98667e52d0d219e29e132245a25639a8d08b1c1b21ecbc41c95bd
import json
from pathlib import Path

import pytest

import provenance_writer


def _read_both(repo_root, slug):
    gen_path = Path(repo_root) / "gen" / slug / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / slug / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return gen_path.read_bytes(), ver_path.read_bytes()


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


def _populated_inputs(component_id):
    h = "sha256:" + "a" * 64
    report = {
        "component_id": component_id,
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
                "adapter_sha256": "sha256:" + "b" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": h,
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
        },
        "verification_report": report,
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


def test_minimal_call_writes_byte_identical_copies(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    result = provenance_writer.write_provenance("comp-foo", _minimal_inputs("comp-foo"), repo_root)
    assert result is None

    gen_bytes, ver_bytes = _read_both(repo_root, "foo")
    assert gen_bytes == ver_bytes
    # Both are the same, valid JSON manifest.
    assert isinstance(json.loads(gen_bytes.decode("utf-8")), dict)


def test_populated_call_with_code_files_writes_byte_identical_copies(tmp_path):
    repo_root = tmp_path / "repo"
    code_dir = repo_root / "gen" / "foo"
    code_dir.mkdir(parents=True)
    (code_dir / "foo.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ac_foo_001.py").write_text(
        "def test_x():\n    assert True\n", encoding="utf-8"
    )

    provenance_writer.write_provenance("comp-foo", _populated_inputs("comp-foo"), repo_root)

    gen_bytes, ver_bytes = _read_both(repo_root, "foo")
    assert gen_bytes == ver_bytes
    assert len(gen_bytes) > 0
    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)


def test_repeated_writes_keep_copies_identical(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-bar-baz", _minimal_inputs("comp-bar-baz"), repo_root)
    first_gen, first_ver = _read_both(repo_root, "bar-baz")
    assert first_gen == first_ver

    provenance_writer.write_provenance(
        "comp-bar-baz", _populated_inputs("comp-bar-baz"), repo_root
    )
    second_gen, second_ver = _read_both(repo_root, "bar-baz")
    assert second_gen == second_ver