# hotdocs-criterion: sha256:f3fccbb52253ac71040adc64029fa8d4c6ef696c5b58d6d9d36cdac2a540685c
import json
from pathlib import Path

import provenance_tracker


def _generation(component_id):
    return {
        "component_id": component_id,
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


def _criterion(cid, covers, result, origin="__absent__"):
    entry = {"id": cid, "covers": covers, "kind": "generated-test", "result": result}
    if result == "fail":
        entry["failure_detail"] = {"message": "assertion failed", "expected": 1, "actual": 2}
        if origin != "__absent__":
            entry["failure_origin"] = origin
    return entry


def _verification(component_id, criteria, requirement_results):
    return {
        "component_id": component_id,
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
        "overall": "fail",
    }


def _write_record(repo_root, component_id, verification):
    attempt_id = "2026-10-25T14:32:01Z-aaaaaa"
    record = {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:h",
        "generation": _generation(component_id),
        "verification": verification,
    }
    d = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    d.mkdir(parents=True, exist_ok=True)
    (d / (attempt_id + ".json")).write_text(json.dumps(record), encoding="utf-8")


def test_implementation_failure_is_kept_and_pass_is_left_out(tmp_path):
    criteria = [
        _criterion("AC-FOO-001", "R-FOO-001", "pass"),
        _criterion("AC-FOO-002", "R-FOO-002", "fail", "implementation"),
    ]
    _write_record(
        tmp_path,
        "comp-foo",
        _verification("comp-foo", criteria, {"R-FOO-001": "pass", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]


def test_test_origin_failure_is_left_out(tmp_path):
    criteria = [
        _criterion("AC-FOO-001", "R-FOO-001", "fail", "test"),
        _criterion("AC-FOO-002", "R-FOO-002", "fail", "implementation"),
    ]
    _write_record(
        tmp_path,
        "comp-foo",
        _verification("comp-foo", criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]


def test_pass_plus_environment_left_out_test_plus_absent_origin_kept(tmp_path):
    criteria = [
        _criterion("AC-FOO-001", "R-FOO-001", "pass"),
        _criterion("AC-FOO-003", "R-FOO-001", "fail", "environment"),
        _criterion("AC-FOO-002", "R-FOO-002", "fail", "test"),
        _criterion("AC-FOO-004", "R-FOO-002", "fail"),
    ]
    _write_record(
        tmp_path,
        "comp-foo",
        _verification("comp-foo", criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"}),
    )
    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)
    assert list(result) == ["R-FOO-002"]