# hotdocs-criterion: sha256:91a806bc8002960ddedf219c64cef938d27360cace7e9d5848c310ab71dcfe75
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_track_015_failure_detail_set_and_bytes_converted(tmp_path):
    repo_root = Path(tmp_path)
    component_id = "comp-foo"

    generation = {
        "component_id": component_id,
        "model": "anthropic:claude-sonnet-5",
        "prompt_version": "v1",
        "files": [{"path": "foo.py", "content": "x = 1\n"}],
        "model_call_error": None,
    }

    failing_criterion = {
        "id": "AC-FOO-004",
        "covers": "R-FOO-004",
        "kind": "compiled",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {
            "message": "m",
            "actual": {"b", "a"},
            "raw": b"x",
        },
    }
    verification = {
        "component_id": component_id,
        "criteria": [failing_criterion],
        "requirement_results": {"R-FOO-004": "fail"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }

    spec_bundle_hash = "sha256:" + "0" * 64

    # Must not raise.
    provenance_tracker.write_attempt_record(
        component_id, generation, verification, spec_bundle_hash, repo_root
    )

    attempts_dir = repo_root / ".hotdocs" / "attempts" / component_id
    assert attempts_dir.is_dir(), "attempts directory was not created: " + str(attempts_dir)

    files = [p for p in attempts_dir.rglob("*") if p.is_file()]
    assert len(files) == 1, "expected exactly one attempt file, found: " + repr(files)

    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert isinstance(data, dict)

    written_verification = data["verification"]
    assert isinstance(written_verification, dict)
    criteria = written_verification["criteria"]
    assert isinstance(criteria, list)

    matching = [c for c in criteria if isinstance(c, dict) and c.get("id") == "AC-FOO-004"]
    assert len(matching) == 1, "failing criterion not found in written record: " + repr(criteria)

    detail = matching[0]["failure_detail"]
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"
    assert detail["message"] == "m"