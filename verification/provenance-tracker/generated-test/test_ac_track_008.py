# hotdocs-criterion: sha256:2a784d14e520d8e7421871005e81a6ad2fe7fda28a8084988847b82ebbaa8ce0
"""AC-TRACK-008: last_requirement_failures returns the failing R-ids of the
most recent AttemptRecord with a non-null verification, leaving out an R-id
whose every non-passing covering criterion failed with failure_origin
"test" or "environment" (R-TRACK-008)."""

import json
from pathlib import Path

import provenance_tracker


COMPONENT_ID = "comp-foo"


def _generation():
    return {
        "component_id": COMPONENT_ID,
        "model_call_error": None,
        "files": [],
    }


def _verification(criteria, requirement_results, overall="fail"):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _write_record(repo_root, timestamp, suffix, verification):
    attempt_id = timestamp + "-" + suffix
    record = {
        "attempt_id": attempt_id,
        "component_id": COMPONENT_ID,
        "timestamp": timestamp,
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": _generation(),
        "verification": verification,
    }
    directory = Path(repo_root) / ".hotdocs" / "attempts" / COMPONENT_ID
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (attempt_id + ".json")
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return path


def _write_older_record(repo_root):
    # An older attempt whose failures differ, so only the most recent counts.
    _write_record(
        repo_root,
        "2026-01-01T00:00:00Z",
        "000001",
        _verification(
            [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                 "result": "fail", "failure_origin": "implementation"},
                {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "compiled",
                 "result": "fail", "failure_origin": "implementation"},
            ],
            {"R-FOO-001": "fail", "R-FOO-003": "fail"},
        ),
    )


def _snapshot(repo_root):
    root = Path(repo_root) / ".hotdocs"
    return {
        str(p): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()
    }


def test_plain_requirement_results_failures(tmp_path):
    _write_older_record(tmp_path)
    _write_record(
        tmp_path,
        "2026-06-01T00:00:00Z",
        "000002",
        _verification(
            [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                 "result": "pass"},
                {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled",
                 "result": "fail", "failure_origin": "implementation"},
            ],
            {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        ),
    )
    before = _snapshot(tmp_path)

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, tmp_path)

    assert list(result) == ["R-FOO-002"]
    assert _snapshot(tmp_path) == before


def test_test_origin_failure_left_out(tmp_path):
    _write_older_record(tmp_path)
    _write_record(
        tmp_path,
        "2026-06-01T00:00:00Z",
        "000002",
        _verification(
            [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "fail", "failure_origin": "test"},
                {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
                 "result": "fail", "failure_origin": "implementation"},
            ],
            {"R-FOO-001": "fail", "R-FOO-002": "fail"},
        ),
    )

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, tmp_path)

    assert list(result) == ["R-FOO-002"]


def test_mixed_origins_pass_environment_and_absent(tmp_path):
    _write_older_record(tmp_path)
    _write_record(
        tmp_path,
        "2026-06-01T00:00:00Z",
        "000002",
        _verification(
            [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                 "result": "pass"},
                {"id": "AC-FOO-002", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "fail", "failure_origin": "environment"},
                {"id": "AC-FOO-003", "covers": "R-FOO-002", "kind": "generated-test",
                 "result": "fail", "failure_origin": "test"},
                {"id": "AC-FOO-004", "covers": "R-FOO-002", "kind": "compiled",
                 "result": "fail"},
            ],
            {"R-FOO-001": "fail", "R-FOO-002": "fail"},
        ),
    )

    result = provenance_tracker.last_requirement_failures(COMPONENT_ID, tmp_path)

    assert list(result) == ["R-FOO-002"]