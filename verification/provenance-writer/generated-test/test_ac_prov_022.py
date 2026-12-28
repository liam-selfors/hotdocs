# hotdocs-criterion: sha256:11bffd55deae0212513b84fb8b778e0f00f81e292320bae342f6c71046cab61e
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


def _read_manifests(repo_root, slug):
    gen_path = Path(repo_root) / "gen" / slug / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / slug / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return gen_path.read_text(encoding="utf-8"), ver_path.read_text(encoding="utf-8")


def _agentic_inputs():
    first = {
        "number": 1,
        "outcome": "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "failed_requirements": ["R-FOO-002"],
        "transcript_sha256": None,
        "notes": "EXTRA-NOTE",
    }
    second = {
        "number": 2,
        "outcome": "passed",
        "retry_feedback": ["R-FOO-002"],
        "error_category": None,
        "failed_requirements": [],
        "transcript_sha256": "sha256:t",
    }
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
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
        "attempt_history": [first, second],
        "gate_versions": {"generator": "generator@3.0.0+v11"},
    }


def test_agentic_generation_and_attempt_history_are_filtered(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _agentic_inputs()

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_text, ver_text = _read_manifests(repo_root, "foo")
    for text in (gen_text, ver_text):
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
        assert manifest["attempts"] is not True

        history = manifest["attempt_history"]
        assert isinstance(history, list)
        assert len(history) == 2
        for entry in history:
            assert set(entry.keys()) == ENTRY_KEYS

        assert history[0] == {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "failed_requirements": ["R-FOO-002"],
            "transcript_sha256": None,
        }
        assert history[1] == {
            "number": 2,
            "outcome": "passed",
            "retry_feedback": ["R-FOO-002"],
            "error_category": None,
            "failed_requirements": [],
            "transcript_sha256": "sha256:t",
        }


def test_absent_attempt_history_and_mode_default(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_text, ver_text = _read_manifests(repo_root, "foo")
    for text in (gen_text, ver_text):
        manifest = json.loads(text)
        assert manifest["attempt_history"] == []
        assert manifest["generation"]["mode"] == "single"