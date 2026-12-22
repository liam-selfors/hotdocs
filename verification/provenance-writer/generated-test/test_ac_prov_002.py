# hotdocs-criterion: sha256:88048efa4c7f59306ad880a78ecb9ea87207a79d8e97f01afaf9d7c0eec1b907
import json
from pathlib import Path

import provenance_writer


def _contains_key(value, key):
    if isinstance(value, dict):
        if key in value:
            return True
        return any(_contains_key(v, key) for v in value.values())
    if isinstance(value, list):
        return any(_contains_key(v, key) for v in value)
    return False


def _inputs():
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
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
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def test_ac_prov_002_fields_copied_from_generation_result_and_no_sample_index(tmp_path):
    repo_root = Path(tmp_path)
    result = provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)
    assert result is None

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest missing at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))

        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v1"
        assert manifest["retry_feedback"] == ["R-FOO-002"]
        assert manifest["spec_bundle_hash"] == "sha256:" + "a" * 64

        assert not _contains_key(manifest, "sample_index"), (
            "sample_index found in " + str(path)
        )
        assert "sample_index" not in path.read_text(encoding="utf-8")