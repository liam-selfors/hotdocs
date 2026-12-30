# hotdocs-criterion: sha256:72b49c05085737240ee030c18143b31a89bba23c72b329d44e1a57dc76d6a70f
import inspect
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_generation_result():
    return {
        "component_id": "comp-foo",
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


def make_verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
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
        "overall": "pass",
    }


def test_ac_track_004_plain_values_and_no_gate_runner_dependency(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    gate_runner_log = log_dir / "component_gate_runner.log"

    # A component-gate-runner stand-in that records if it is ever loaded.
    runner_dir = repo_root / "gen" / "component-gate-runner"
    runner_dir.mkdir(parents=True)
    runner_source = (
        "from pathlib import Path\n"
        "with open(" + repr(str(gate_runner_log)) + ", 'a', encoding='utf-8') as _f:\n"
        "    _f.write('loaded\\n')\n"
    )
    (runner_dir / "component_gate_runner.py").write_text(runner_source, encoding="utf-8")

    generation_result = make_generation_result()
    verification_report = make_verification_report()
    expected_generation = json.loads(json.dumps(generation_result))
    expected_verification = json.loads(json.dumps(verification_report))

    record = provenance_tracker.write_attempt_record(
        "comp-foo",
        generation_result,
        verification_report,
        "sha256:abc",
        repo_root,
    )

    # Generation and verification values come from the two dicts.
    assert field(record, "generation") == expected_generation
    assert field(record, "verification") == expected_verification
    assert field(record, "component_id") == "comp-foo"
    assert field(record, "spec_bundle_hash") == "sha256:abc"

    # Exactly one file under .hotdocs/attempts/comp-foo/.
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.rglob("*") if p.is_file()]
    assert len(files) == 1, files

    # The written file carries the same plain values.
    written = json.loads(files[0].read_text(encoding="utf-8"))
    assert written["generation"] == expected_generation
    assert written["verification"] == expected_verification

    # component-gate-runner was never loaded.
    assert not gate_runner_log.exists()

    # The module source never names component-gate-runner's module or type.
    source = inspect.getsource(provenance_tracker)
    assert "component_gate_runner" not in source
    assert "ComponentPipelineResult" not in source