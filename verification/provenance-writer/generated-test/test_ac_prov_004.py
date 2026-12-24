# hotdocs-criterion: sha256:a7a577242af90600d9fb8bdc6b2bfeb1b8055f52b649cb3f3dc918b87c6cdee9
import json

import provenance_writer


def _minimal_inputs(provenance_hit):
    # Every gate's own result reports a cache miss, so a writer that
    # inferred provenance_hit from any gate would not produce true.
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
    }


def test_ac_prov_004_provenance_hit_true_is_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    result = provenance_writer.write_provenance(
        "comp-foo", _minimal_inputs(True), repo_root
    )
    assert result is None

    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert ver_manifest.is_file()

    for path in (gen_manifest, ver_manifest):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is True