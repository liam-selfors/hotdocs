# hotdocs-criterion: sha256:a712bc256e8fe43ef8aac10ea844d0a070864fec9bcb072674f085e77d7bf4d8
import copy
import inspect
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_track_004_plain_value_inputs_and_no_gate_runner_dependency(tmp_path):
    repo_root = Path(tmp_path)

    generation_result = {
        "component_id": "comp-foo",
        "model": "anthropic:claude-sonnet-5",
        "seed": 0,
        "prompt_version": "v1",
        "files": [{"path": "foo.py", "content": "x = 1\n"}],
        "model_call_error": None,
    }
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
                "failure_origin": "implementation",
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "0" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "fail",
    }
    expected_generation = copy.deepcopy(generation_result)
    expected_verification = copy.deepcopy(verification_report)

    record = provenance_tracker.write_attempt_record(
        "comp-foo", generation_result, verification_report, "sha256:abc", repo_root
    )

    # The generation and verification values come from those two dicts.
    assert field(record, "generation") == expected_generation
    assert field(record, "verification") == expected_verification

    # Exactly one file exists under .hotdocs/attempts/comp-foo/.
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.rglob("*") if p.is_file()]
    assert len(files) == 1, files

    # The module source never names component-gate-runner or its result type.
    source = inspect.getsource(provenance_tracker)
    assert "component_gate_runner" not in source
    assert "ComponentPipelineResult" not in source