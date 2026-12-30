# hotdocs-criterion: sha256:07d4b61edfc205db5d492f63505d7e0a602c8c29f0406bee57dec1b1f334b444
import json
from pathlib import Path

import provenance_tracker


COMPONENT_ID = "comp-foo"
ATTEMPT_ID = "2026-10-25T14:32:01Z-a1b2c3"
TIMESTAMP = "2026-10-25T14:32:01Z"


def _generation_result():
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _criterion(criterion_id, covers, result, failure_origin="implementation", omit_origin=False):
    entry = {
        "id": criterion_id,
        "covers": covers,
        "kind": "generated-test",
        "result": result,
    }
    if result == "fail":
        entry["failure_detail"] = {
            "message": "assertion failed",
            "expected": 1,
            "actual": 2,
        }
        if not omit_origin:
            entry["failure_origin"] = failure_origin
    return entry


def _verification(criteria, requirement_results, overall="fail"):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _write_record(repo_root, verification):
    attempts_dir = Path(repo_root) / ".hotdocs" / "attempts" / COMPONENT_ID
    attempts_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "attempt_id": ATTEMPT_ID,
        "component_id": COMPONENT_ID,
        "timestamp": TIMESTAMP,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "generation": _generation_result(),
        "verification": verification,
    }
    path = attempts_dir / (ATTEMPT_ID + ".json")
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return path


def _assert_exactly(result, expected):
    assert isinstance(result, list)
    assert list(result) == expected


def test_implementation_failure_is_kept_and_pass_left_out(tmp_path):
    repo_root = tmp_path
    verification = _verification(
        criteria=[
            _criterion("AC-FOO-001", "R-FOO-001", "pass"),
            _criterion("AC-FOO-002", "R-FOO-002", "fail", failure_origin="implementation"),
        ],
        requirement_results={"R-FOO-001": "pass", "R-FOO-002": "fail"},
    )
    _write_record(repo_root, verification)

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, repo_root)

    _assert_exactly(result, ["R-FOO-002"])


def test_test_origin_failure_is_left_out(tmp_path):
    repo_root = tmp_path
    verification = _verification(
        criteria=[
            _criterion("AC-FOO-001", "R-FOO-001", "fail", failure_origin="test"),
            _criterion("AC-FOO-002", "R-FOO-002", "fail", failure_origin="implementation"),
        ],
        requirement_results={"R-FOO-001": "fail", "R-FOO-002": "fail"},
    )
    _write_record(repo_root, verification)

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, repo_root)

    _assert_exactly(result, ["R-FOO-002"])


def test_pass_plus_environment_left_out_test_plus_absent_origin_kept(tmp_path):
    repo_root = tmp_path
    verification = _verification(
        criteria=[
            _criterion("AC-FOO-001", "R-FOO-001", "pass"),
            _criterion("AC-FOO-002", "R-FOO-001", "fail", failure_origin="environment"),
            _criterion("AC-FOO-003", "R-FOO-002", "fail", failure_origin="test"),
            _criterion("AC-FOO-004", "R-FOO-002", "fail", omit_origin=True),
        ],
        requirement_results={"R-FOO-001": "fail", "R-FOO-002": "fail"},
    )
    _write_record(repo_root, verification)

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, repo_root)

    _assert_exactly(result, ["R-FOO-002"])