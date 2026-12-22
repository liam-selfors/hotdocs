# hotdocs-criterion: sha256:0448a260c05aa89fa40aea8c7367facca6310a4c539b8b8b2cd4413ceffbc5ad
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"

ATTEMPT_KEYS = {
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
}


def manifest_paths(repo_root):
    return [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]


def read_manifests(repo_root):
    out = []
    for path in manifest_paths(repo_root):
        assert path.is_file(), "missing manifest: " + str(path)
        text = path.read_text(encoding="utf-8")
        out.append((text, json.loads(text)))
    return out


def test_agentic_generation_attempts_and_history_are_written_without_extras(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:bundle",
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "agentic",
        "transcript_sha256": "sha256:t",
        "turns": 9,
        "tool_calls": 30,
        "isolation": "sandbox-exec",
        "transcript": "RAW-TRANSCRIPT",
    }
    attempt_history = [
        {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "failed_requirements": ["R-FOO-002"],
            "transcript_sha256": "sha256:a1",
            "notes": "EXTRA-NOTE",
        },
        {
            "number": 2,
            "outcome": "passed",
            "retry_feedback": ["R-FOO-002"],
            "error_category": None,
            "failed_requirements": [],
            "transcript_sha256": "sha256:a2",
        },
    ]
    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": attempt_history,
        "gate_versions": {"generator": "generator@3.0.0+v11"},
    }

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for text, manifest in read_manifests(repo_root):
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
            assert set(entry.keys()) == ATTEMPT_KEYS
        assert history[0]["number"] == 1
        assert history[0]["outcome"] == "verification_failed"
        assert history[0]["failed_requirements"] == ["R-FOO-002"]
        assert history[0]["transcript_sha256"] == "sha256:a1"
        assert history[1]["number"] == 2
        assert history[1]["outcome"] == "passed"
        assert history[1]["retry_feedback"] == ["R-FOO-002"]
        assert history[1]["transcript_sha256"] == "sha256:a2"
        assert "RAW-TRANSCRIPT" not in text
        assert "EXTRA-NOTE" not in text


def test_absent_history_and_mode_default_to_empty_and_single(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for _text, manifest in read_manifests(repo_root):
        assert manifest["attempt_history"] == []
        assert manifest["generation"]["mode"] == "single"