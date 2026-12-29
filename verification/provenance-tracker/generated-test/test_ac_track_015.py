# hotdocs-criterion: sha256:dab562bb718bac47a8c3b3c9969ca4fd457ee8908e0d77b8212f8579ae403b03
import json
from pathlib import Path

import provenance_tracker


COMPONENT_ID = "comp-foo"
CRITERION_ID = "AC-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def _verification_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {
                "id": CRITERION_ID,
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {
                    "message": "m",
                    "actual": {"b", "a"},
                    "raw": b"x",
                },
                "failure_origin": "implementation",
            }
        ],
        "requirement_results": {"R-FOO-001": "fail"},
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


def test_ac_track_015_set_and_bytes_in_failure_detail_are_converted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Must not raise.
    provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        _generation_result(),
        _verification_report(),
        "sha256:h",
        repo_root,
    )

    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.iterdir() if p.is_file()]
    assert len(files) == 1, files

    record = json.loads(files[0].read_text(encoding="utf-8"))
    assert isinstance(record, dict)

    verification = record["verification"]
    assert isinstance(verification, dict)
    matching = [c for c in verification["criteria"] if c.get("id") == CRITERION_ID]
    assert len(matching) == 1, verification["criteria"]

    detail = matching[0]["failure_detail"]
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"