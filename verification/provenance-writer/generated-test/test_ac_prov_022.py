# hotdocs-criterion: sha256:08f483d36a844885fbdf13236ae95e42185410b0c4d98409e515ab2f08df541f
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


def test_agentic_generation_and_attempt_history_are_written_filtered(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    component_id = "comp-foo"

    first_entry = {
        "number": 1,
        "outcome": "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "failed_requirements": ["R-FOO-002"],
        "transcript_sha256": "sha256:a1",
        "notes": "EXTRA-NOTE",
    }
    second_entry = {
        "number": 2,
        "outcome": "passed",
        "retry_feedback": ["R-FOO-002"],
        "error_category": None,
        "failed_requirements": [],
        "transcript_sha256": "sha256:a2",
    }
    inputs = {
        "component_id": component_id,
        "generation_result": {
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
        },
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [first_entry, second_entry],
        "gate_versions": {"generator": "generator@3.0.0+v11"},
    }

    provenance_writer.write_provenance(component_id, inputs, repo_root)

    for path in _manifest_paths(repo_root, "foo"):
        assert path.is_file(), str(path)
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
        expected_first = {k: v for k, v in first_entry.items() if k in ENTRY_KEYS}
        assert history[0] == expected_first
        assert history[1] == second_entry


def test_absent_attempt_history_and_mode_default(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    component_id = "comp-foo"

    inputs = {
        "component_id": component_id,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    provenance_writer.write_provenance(component_id, inputs, repo_root)

    for path in _manifest_paths(repo_root, "foo"):
        assert path.is_file(), str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert manifest["attempt_history"] == []
        assert manifest["generation"]["mode"] == "single"