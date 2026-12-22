# hotdocs-criterion: sha256:1ae7e41bf9f1ca636496436778979f2f7dc05b9c9a6cc0b18a88d77004548871
import json

import provenance_writer


def _inputs(provenance_hit):
    # Every gate's own result reports no cache hit, so a manifest that
    # records a hit can only have taken it from the caller's own field.
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "a" * 64,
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
        "provenance_hit": provenance_hit,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
        "spec_bundle_parts": None,
    }


def test_ac_prov_004_provenance_hit_true_is_recorded(tmp_path):
    provenance_writer.write_provenance("comp-foo", _inputs(True), tmp_path)

    gen_manifest = tmp_path / "gen" / "foo" / ".provenance.json"
    verification_manifest = tmp_path / "verification" / "foo" / ".provenance.json"

    for path in (gen_manifest, verification_manifest):
        assert path.is_file(), path
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is True