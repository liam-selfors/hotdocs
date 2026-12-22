# hotdocs-criterion: sha256:6740ee9748e8b4ba8eb79a3acc16e2bf431bf8011cf8ad6d38122367482aeb67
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
}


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
    report = {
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
        "mutation_survivors": ["foo.py:1: a -> b"],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "a" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "b" * 64,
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
        "verification_report": report,
        "license_scan_result": {"component_id": "comp-foo", "evaluated": False},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": []},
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
        "an_extra_input_key": "must not be written",
    }


def _manifest_paths(repo_root):
    return [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]


def _check_written(repo_root):
    for path in _manifest_paths(repo_root):
        assert path.is_file(), "manifest not written at " + str(path)
        text = path.read_bytes().decode("utf-8")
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
        assert keys == EXPECTED_KEYS
        assert len(data) == len(EXPECTED_KEYS)


def test_minimal_call_writes_json_with_exact_key_set(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    result = provenance_writer.write_provenance("comp-foo", _minimal_inputs(), repo_root)
    assert result is None
    _check_written(repo_root)


def test_populated_call_writes_json_with_exact_key_set(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / "foo.py").write_text("x = 1\n", encoding="utf-8")
    provenance_writer.write_provenance("comp-foo", _populated_inputs(), repo_root)
    _check_written(repo_root)