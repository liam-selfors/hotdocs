# hotdocs-criterion: sha256:38461e8e48373fc1f537caa75502bdc013ae02f84187f906cb0291397d3e2a51
"""AC-PROV-010: both copies of the provenance manifest are byte-identical.

Given a completed write_provenance call
When both gen/<component>/.provenance.json and
  verification/<component>/.provenance.json are read back
Then their contents are byte-identical
"""

import json
from pathlib import Path

import pytest

import provenance_writer


def _paths(repo_root, slug):
    gen_path = Path(repo_root) / "gen" / slug / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / slug / ".provenance.json"
    return gen_path, ver_path


def _assert_identical(repo_root, slug):
    gen_path, ver_path = _paths(repo_root, slug)
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    gen_bytes = gen_path.read_bytes()
    ver_bytes = ver_path.read_bytes()
    assert len(gen_bytes) > 0
    assert gen_bytes == ver_bytes
    # Both are the same logical artifact: a JSON object manifest.
    parsed = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(parsed, dict)
    return gen_bytes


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


def _populated_inputs(component_id, slug):
    verification_report = {
        "component_id": component_id,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass",
             "test_authoring": {"model": "m", "seed": 0, "prompt_version": "v1", "cache_hit": False}},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:3: a < b -> a >= b"],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "a" * 64,
                    "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
    }
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {slug + ".py": "def f():\n    return 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": ["R-FOO-002"],
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": verification_report,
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
             "error_category": None, "failed_requirements": ["R-FOO-002"],
             "transcript_sha256": None},
            {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-002"],
             "error_category": None, "failed_requirements": [],
             "transcript_sha256": None},
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "2" * 64,
                              "dependency_code": "sha256:" + "3" * 64},
    }


def test_minimal_call_writes_byte_identical_copies(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    provenance_writer.write_provenance("comp-foo", _minimal_inputs("comp-foo"), repo_root)
    _assert_identical(repo_root, "foo")


def test_populated_call_with_code_files_writes_byte_identical_copies(tmp_path):
    repo_root = tmp_path / "repo"
    slug = "foo-bar"
    component_id = "comp-" + slug
    code_dir = repo_root / "gen" / slug
    code_dir.mkdir(parents=True)
    (code_dir / "foo_bar.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    test_dir = repo_root / "verification" / slug / "generated-test"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ac_foo_002.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")

    provenance_writer.write_provenance(component_id, _populated_inputs(component_id, slug), repo_root)
    _assert_identical(repo_root, slug)


def test_rewrite_over_existing_manifests_keeps_copies_identical(tmp_path):
    repo_root = tmp_path / "repo"
    slug = "foo-bar"
    component_id = "comp-" + slug
    code_dir = repo_root / "gen" / slug
    code_dir.mkdir(parents=True)
    (code_dir / "foo_bar.py").write_text("X = 1\n", encoding="utf-8")

    provenance_writer.write_provenance(component_id, _minimal_inputs(component_id), repo_root)
    _assert_identical(repo_root, slug)

    # A second completed call, with different inputs, over the existing files.
    provenance_writer.write_provenance(component_id, _populated_inputs(component_id, slug), repo_root)
    _assert_identical(repo_root, slug)