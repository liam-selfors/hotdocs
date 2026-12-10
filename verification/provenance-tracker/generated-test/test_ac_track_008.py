# hotdocs-criterion: sha256:278bf62e0adb522148dfbac2fea6007128899a305de86e2c77398a92bb410c73
import json
from pathlib import Path

import provenance_tracker


ATTEMPT_ID = "2026-10-25T14:32:01Z-a1b2c3"


def _write_attempt(repo_root, criteria, requirement_results):
    attempts_dir = Path(repo_root) / ".hotdocs" / "attempts" / "comp-foo"
    attempts_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "attempt_id": ATTEMPT_ID,
        "component_id": "comp-foo",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": {
            "component_id": "comp-foo",
            "model": "claude-sonnet-5",
            "prompt_version": "v1",
            "files": [],
            "model_call_error": None,
        },
        "verification": {
            "component_id": "comp-foo",
            "criteria": criteria,
            "requirement_results": requirement_results,
            "interface_drift": False,
            "mutation_score": None,
            "mutation_error": None,
            "assets": [],
            "drivers": [],
            "overall": "fail",
        },
    }
    path = attempts_dir / (ATTEMPT_ID + ".json")
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return path


def _snapshot(repo_root):
    root = Path(repo_root) / ".hotdocs" / "attempts"
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_plain_pass_fail_mapping_returns_failing_ids(tmp_path):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
            "failure_origin": "implementation",
        },
    ]
    _write_attempt(tmp_path, criteria, {"R-FOO-001": "pass", "R-FOO-002": "fail"})
    before = _snapshot(tmp_path)

    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)

    assert list(result) == ["R-FOO-002"]
    assert _snapshot(tmp_path) == before


def test_test_origin_failure_is_left_out(tmp_path):
    criteria = [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "test",
        },
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "implementation",
        },
    ]
    _write_attempt(tmp_path, criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"})

    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)

    assert list(result) == ["R-FOO-002"]


def test_environment_and_pass_excluded_missing_origin_counts_as_implementation(tmp_path):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "environment",
        },
        {
            "id": "AC-FOO-003",
            "covers": "R-FOO-002",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "test",
        },
        {
            "id": "AC-FOO-004",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
        },
    ]
    _write_attempt(tmp_path, criteria, {"R-FOO-001": "fail", "R-FOO-002": "fail"})

    result = provenance_tracker.last_requirement_failures("comp-foo", tmp_path)

    assert list(result) == ["R-FOO-002"]