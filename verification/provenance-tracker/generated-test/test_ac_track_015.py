# hotdocs-criterion: sha256:4110d65908f6dd7f00c6a7d99a4cdc58620f2480c823fe46019a96679dfbd8a7
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation(component_id):
    return {
        "component_id": component_id,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "seed": 0,
        "files": [{"path": "foo.py", "content": "x = 1\n"}],
        "model_call_error": None,
    }


def _verification(component_id):
    return {
        "component_id": component_id,
        "criteria": [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "implementation",
                "failure_detail": {
                    "message": "m",
                    "actual": {"b", "a"},
                    "raw": b"x",
                },
            }
        ],
        "requirement_results": {"R-FOO-001": "fail"},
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


def test_ac_track_015_set_and_bytes_in_failure_detail_are_written_as_json(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    component_id = "comp-foo"

    # Must not raise.
    provenance_tracker.write_attempt_record(
        component_id,
        _generation(component_id),
        _verification(component_id),
        "sha256:" + "0" * 64,
        repo_root,
    )

    attempts_dir = repo_root / ".hotdocs" / "attempts" / component_id
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.rglob("*") if p.is_file()]
    assert len(files) == 1, files

    record = json.loads(files[0].read_text(encoding="utf-8"))
    verification = record["verification"]
    assert verification is not None
    criteria = verification["criteria"]
    matching = [c for c in criteria if c.get("id") == "AC-FOO-001"]
    assert len(matching) == 1
    detail = matching[0]["failure_detail"]
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"
    assert detail["message"] == "m"