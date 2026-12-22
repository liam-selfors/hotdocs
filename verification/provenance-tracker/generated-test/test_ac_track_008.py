# hotdocs-criterion: sha256:e1d552b254643312d2b38be3838a9f96028786d84068336de0a07df417343c5b
import json
from pathlib import Path

import provenance_tracker


ATTEMPT_ID = "2026-10-25T14:32:01Z-a1b2c3"


def _generation():
    return {
        "component_id": "comp-foo",
        "model": "anthropic:claude-sonnet-5",
        "prompt_version": "v1",
        "files": [],
        "model_call_error": None,
    }


def _verification(criteria, requirement_results):
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _write_record(repo_root, verification):
    record = {
        "attempt_id": ATTEMPT_ID,
        "component_id": "comp-foo",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": _generation(),
        "verification": verification,
    }
    attempts = Path(repo_root) / ".hotdocs" / "attempts" / "comp-foo"
    attempts.mkdir(parents=True, exist_ok=True)
    (attempts / (ATTEMPT_ID + ".json")).write_text(json.dumps(record, indent=2))


def test_plain_failing_requirement_is_returned(tmp_path):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
            "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
            "failure_origin": "implementation",
        },
    ]
    _write_record(
        tmp_path,
        _verification(criteria, {"R-FOO-001": "pass", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]


def test_requirement_failing_only_by_test_origin_is_left_out(tmp_path):
    criteria = [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "no sound test", "expected": None, "actual": None},
            "failure_origin": "test",
        },
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "assert failed", "expected": 5, "actual": 3},
            "failure_origin": "implementation",
        },
    ]
    _write_record(
        tmp_path,
        _verification(criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]


def test_pass_plus_environment_left_out_test_plus_absent_origin_kept(tmp_path):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {
            "id": "AC-FOO-003",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "env not provisioned", "expected": None, "actual": None},
            "failure_origin": "environment",
        },
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "no sound test", "expected": None, "actual": None},
            "failure_origin": "test",
        },
        {
            "id": "AC-FOO-004",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
            "failure_detail": {"message": "assert failed", "expected": 1, "actual": 0},
        },
    ]
    _write_record(
        tmp_path,
        _verification(criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]