# hotdocs-criterion: sha256:76a6ab76f4ae223776b9731786797ec3bb0045af203fca25870fd070f4cfe24c
import json
from pathlib import Path

import provenance_writer


def _find_key(value, key):
    if isinstance(value, dict):
        if key in value:
            return True
        return any(_find_key(v, key) for v in value.values())
    if isinstance(value, list):
        return any(_find_key(v, key) for v in value)
    return False


def test_ac_prov_002(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "down"},
        "refused": None,
        "retry_feedback": ["R-FOO-002"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    inputs = {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v1"
        assert manifest["retry_feedback"] == ["R-FOO-002"]
        assert not _find_key(manifest, "sample_index")
        assert "sample_index" not in path.read_text(encoding="utf-8")