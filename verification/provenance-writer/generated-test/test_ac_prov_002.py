# hotdocs-criterion: sha256:02d55e688f52cb930702bc173b9df89f9fc2df6b6a17aaa93a6ad0c4d6cf74e3
import json

import provenance_writer


def _keys_anywhere(value):
    found = set()
    if isinstance(value, dict):
        for k, v in value.items():
            found.add(k)
            found |= _keys_anywhere(v)
    elif isinstance(value, list):
        for item in value:
            found |= _keys_anywhere(item)
    return found


def _inputs():
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-002"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        # An extra field the writer must ignore, never write.
        "sample_index": 3,
    }
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def test_ac_prov_002_generation_fields_copied_and_no_sample_index(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        text = path.read_text(encoding="utf-8")
        manifest = json.loads(text)

        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v1"
        assert manifest["retry_feedback"] == ["R-FOO-002"]

        assert "sample_index" not in _keys_anywhere(manifest)
        assert "sample_index" not in text