# hotdocs-criterion: sha256:0eebb9868a6e7e65d5c1c0c50e68c614c9b8fe663101fb7c4885a2ae1e16a6e0
"""AC-PROV-003: gate_versions holds exactly the gates' own reported versions.

Given reported versions from cache-manager, criterion-compiler, and
license-scanner, when write_provenance runs, then gate_versions contains
exactly those three reported values, unmodified (R-PROV-003).
"""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"

# Each gate's own reported version, as that gate reports it. The values are
# deliberately distinctive (build metadata, pre-release suffixes, odd
# characters) so any normalization, truncation or invention is visible.
REPORTED_GATE_VERSIONS = {
    "cache_manager": "cache_manager@2.7.1+rc.3",
    "compiler": "compiler@11.0.4-sealed+" + "c" * 12,
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _inputs(gate_versions):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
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
        "license_scan_result": {
            "component_id": COMPONENT_ID,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False,
            "reason": "no-reference-corpus",
            "similarity_score": None,
            "block_threshold": None,
            "blocked": False,
            "matches": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "secret_scan_result": {
            "scope": "full",
            "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "digests": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": gate_versions,
    }


def _read_manifest(path):
    assert path.is_file(), "manifest not written: " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_ac_prov_003_gate_versions_are_exactly_the_reported_values(tmp_path):
    repo_root = Path(tmp_path)
    handed = copy.deepcopy(REPORTED_GATE_VERSIONS)

    result = provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(handed), repo_root
    )
    assert result is None

    # The inputs handed in are not altered either.
    assert handed == REPORTED_GATE_VERSIONS

    for manifest_path in (
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ):
        manifest = _read_manifest(manifest_path)
        assert "gate_versions" in manifest
        gate_versions = manifest["gate_versions"]
        assert isinstance(gate_versions, dict)
        # Exactly those three keys: nothing invented, nothing dropped.
        assert set(gate_versions) == set(REPORTED_GATE_VERSIONS), gate_versions
        # Each value unmodified, byte for byte.
        for key, value in REPORTED_GATE_VERSIONS.items():
            assert gate_versions[key] == value, (key, gate_versions[key], value)
        assert gate_versions == REPORTED_GATE_VERSIONS


def test_ac_prov_003_different_reported_values_flow_through_unchanged(tmp_path):
    """A second, different set of reports proves nothing is hardcoded."""
    repo_root = Path(tmp_path)
    other = {
        "cache_manager": "cache_manager@0.0.1",
        "compiler": "compiler@99.88.77",
        "license_scanner": "license_scanner@4.0.3+" + "b" * 12,
    }

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(copy.deepcopy(other)), repo_root
    )

    for manifest_path in (
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ):
        manifest = _read_manifest(manifest_path)
        assert manifest["gate_versions"] == other