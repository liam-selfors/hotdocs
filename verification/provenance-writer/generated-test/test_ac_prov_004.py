# hotdocs-criterion: sha256:33c09cbf9c4ab2626c65ea860eb674a496615ce5f850d759757bab29e94484ee
"""AC-PROV-004: Given ProvenanceInputs with provenance_hit true,
when write_provenance runs, then the manifest's provenance_hit is true.

Covers R-PROV-004: provenance_hit is copied from the caller's own input,
never recomputed or inferred from any gate's own result.
"""

import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _inputs(provenance_hit, generation_cache_hit):
    # A valid minimal call (provenance-writer-fixtures.md "Required inputs"),
    # with every gate's own cache flag set opposite to provenance_hit so a
    # writer that inferred the value from a gate's result would be caught.
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": generation_cache_hit,
            "files": {},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": None,
        "license_scan_result": {"cache_hit": generation_cache_hit},
        "secret_scan_result": {"cache_hit": generation_cache_hit},
        "provenance_hit": provenance_hit,
        "attempts": 1,
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    paths = [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_ac_prov_004_provenance_hit_true_is_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(True, generation_cache_hit=False), repo_root
    )

    for manifest in _read_manifests(repo_root):
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is True


def test_ac_prov_004_provenance_hit_false_is_written_as_given(tmp_path):
    # Contrast case: the value follows the input, not a constant and not
    # any gate's own cache_hit.
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(False, generation_cache_hit=True), repo_root
    )

    for manifest in _read_manifests(repo_root):
        assert "provenance_hit" in manifest
        assert manifest["provenance_hit"] is False