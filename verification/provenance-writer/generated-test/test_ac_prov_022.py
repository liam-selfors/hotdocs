# hotdocs-criterion: sha256:f02fe2e56a1e36709c184ae731eca63020dd15b1b25a1542534e097a5d2b9a6d
import json
from pathlib import Path

import provenance_writer


ENTRY_KEYS = {
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
}


def _manifest_paths(repo_root, slug):
    return [
        Path(repo_root) / "gen" / slug / ".provenance.json",
        Path(repo_root) / "verification" / slug / ".provenance.json",
    ]


def _base_inputs(component_id, generation_result):
    return {
        "component_id": component_id,
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def test_agentic_generation_and_attempt_history_filtered(tmp_path):
    component_id = "comp-foo"
    generation_result = {
        "component_id": component_id,
        "files": {},
        "model_call_error": None,
        "refused": None,
        "mode": "agentic",
        "transcript_sha256": "sha256:t",
        "turns": 9,
        "tool_calls": 30,
        "isolation": "sandbox-exec",
        "transcript": "RAW-TRANSCRIPT",
    }
    inputs = _base_inputs(component_id, generation_result)
    inputs["gate_versions"] = {"generator": "generator@3.0.0+v11"}
    inputs["attempts"] = 2
    inputs["attempt_history"] = [
        {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "failed_requirements": ["R-FOO-002"],
            "transcript_sha256": None,
            "notes": "EXTRA-NOTE",
        },
        {
            "number": 2,
            "outcome": "passed",
            "retry_feedback": ["R-FOO-002"],
            "error_category": None,
            "failed_requirements": [],
            "transcript_sha256": None,
        },
    ]

    provenance_writer.write_provenance(component_id, inputs, tmp_path)

    for path in _manifest_paths(tmp_path, "foo"):
        assert path.is_file(), path
        text = path.read_text(encoding="utf-8")
        assert "RAW-TRANSCRIPT" not in text
        assert "EXTRA-NOTE" not in text
        manifest = json.loads(text)

        assert manifest["generation"] == {
            "mode": "agentic",
            "generator_version": "generator@3.0.0+v11",
            "transcript_sha256": "sha256:t",
            "turns": 9,
            "tool_calls": 30,
            "isolation": "sandbox-exec",
        }
        assert manifest["attempts"] == 2
        history = manifest["attempt_history"]
        assert isinstance(history, list)
        assert len(history) == 2
        for entry in history:
            assert set(entry.keys()) == ENTRY_KEYS
        assert history[0]["number"] == 1
        assert history[0]["outcome"] == "verification_failed"
        assert history[0]["failed_requirements"] == ["R-FOO-002"]
        assert history[1]["number"] == 2
        assert history[1]["outcome"] == "passed"
        assert history[1]["retry_feedback"] == ["R-FOO-002"]


def test_absent_attempt_history_and_mode_defaults(tmp_path):
    component_id = "comp-foo"
    generation_result = {"files": {}}
    inputs = _base_inputs(component_id, generation_result)

    provenance_writer.write_provenance(component_id, inputs, tmp_path)

    for path in _manifest_paths(tmp_path, "foo"):
        assert path.is_file(), path
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert manifest["attempt_history"] == []
        assert manifest["generation"]["mode"] == "single"