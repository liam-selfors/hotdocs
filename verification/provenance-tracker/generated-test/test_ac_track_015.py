# hotdocs-criterion: sha256:5d4ba3b7743ec70eebe33493abdfb2acb22fb0450121afe71261d7d3f56b2f1b
import json
from pathlib import Path

import provenance_tracker


COMPONENT_ID = "comp-foo"
SPEC_BUNDLE_HASH = "sha256:h"
CRITERION_ID = "AC-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_generation_result():
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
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


def make_verification_report():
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


def test_failure_detail_with_set_and_bytes_is_written_as_plain_json(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    generation = make_generation_result()
    verification = make_verification_report()

    # Must not raise.
    provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        generation,
        verification,
        SPEC_BUNDLE_HASH,
        repo_root,
    )

    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.iterdir() if p.is_file()]
    assert len(files) == 1, files

    record = json.loads(files[0].read_text(encoding="utf-8"))
    assert isinstance(record, dict)

    written_verification = record["verification"]
    assert isinstance(written_verification, dict)
    criteria = written_verification["criteria"]
    assert isinstance(criteria, list)
    matching = [c for c in criteria if isinstance(c, dict) and c.get("id") == CRITERION_ID]
    assert len(matching) == 1, criteria

    detail = matching[0]["failure_detail"]
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"