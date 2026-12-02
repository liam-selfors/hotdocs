# hotdocs-criterion: sha256:cadf115c5c4ec69611c2f84f9c5e28dc03092484c88da87dd5eff6d2944c1c68
import json
from pathlib import Path

import provenance_writer


def _inputs():
    # Every gate's own result says "no cache hit", so a provenance_hit of
    # true in the manifest can only come from the caller's own field.
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "0" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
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
        "license_scan_result": {"cache_hit": False},
        "secret_scan_result": {"cache_hit": False},
        "provenance_hit": True,
        "attempts": 1,
        "gate_versions": {},
    }


def test_ac_prov_004_provenance_hit_true_is_written(tmp_path):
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
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is True