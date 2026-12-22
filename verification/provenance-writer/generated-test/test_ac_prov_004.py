# hotdocs-criterion: sha256:70f7652cc0264fda6cb239d8a0507adc5cfba710d8d7e16d9d44712965c0c94c
import json
from pathlib import Path

import pytest

import provenance_writer


def _inputs(provenance_hit):
    # Every gate's own result reports no cache hit, so a true provenance_hit
    # can only come from the caller's own ProvenanceInputs field.
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "0" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": not provenance_hit,
            "files": {},
            "model_call_error": {"category": "network", "message": "down"},
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": None,
        "license_scan_result": {"cache_hit": not provenance_hit},
        "secret_scan_result": {"cache_hit": not provenance_hit},
        "provenance_hit": provenance_hit,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _read_manifests(repo_root, slug):
    paths = [
        repo_root / "gen" / slug / ".provenance.json",
        repo_root / "verification" / slug / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_provenance_hit_true_is_written_true(tmp_path):
    repo_root = Path(tmp_path)
    provenance_writer.write_provenance("comp-foo", _inputs(True), repo_root)

    for manifest in _read_manifests(repo_root, "foo"):
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is True


def test_provenance_hit_false_is_written_false(tmp_path):
    # Companion check: the value follows the input rather than being fixed.
    repo_root = Path(tmp_path)
    provenance_writer.write_provenance("comp-foo", _inputs(False), repo_root)

    for manifest in _read_manifests(repo_root, "foo"):
        assert manifest["provenance_hit"] is False