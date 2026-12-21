# hotdocs-criterion: sha256:db97cffa6bcf9ccab62361f25d058aba7dc845be3e232f5c7d483f637c63bbcd
import inspect
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation_result():
    return {
        "component_id": "comp-foo",
        "model": "anthropic:claude-sonnet-5",
        "seed": 0,
        "prompt_version": "v1",
        "files": [{"path": "foo.py", "content": "x = 1\n"}],
        "model_call_error": None,
        "cache_hit": False,
    }


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {"message": "boom", "expected": 5, "actual": 3},
                "failure_origin": "implementation",
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a -> b"],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:00",
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "fail",
    }


def test_ac_track_004_plain_values_and_no_gate_runner_dependency(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    generation_result = _generation_result()
    verification_report = _verification_report()
    expected_generation = _generation_result()
    expected_verification = _verification_report()

    record = provenance_tracker.write_attempt_record(
        "comp-foo", generation_result, verification_report, "sha256:abc", repo_root
    )

    assert record is not None
    assert field(record, "generation") == expected_generation
    assert field(record, "verification") == expected_verification

    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.rglob("*") if p.is_file()]
    assert len(files) == 1, files

    source = inspect.getsource(provenance_tracker)
    assert "component_gate_runner" not in source
    assert "ComponentPipelineResult" not in source