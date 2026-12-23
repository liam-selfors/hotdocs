# hotdocs-criterion: sha256:a8fea456ee087b2dd8e6393012a9414b3249fa48bc1dfa3ac30a60d56ee6d006
"""AC-PROV-007: clean license and secret scan results are still recorded.

Given a clean LicenseScanResult and a clean SecretScanResult
When write_provenance runs
Then both license_scan and secret_scan are present in the manifest, even
though neither flagged anything.
"""

import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _clean_license_scan_result():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+" + "a" * 12,
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.0,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _clean_secret_scan_result():
    return {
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
    }


def _inputs():
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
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
        "license_scan_result": _clean_license_scan_result(),
        "secret_scan_result": _clean_secret_scan_result(),
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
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


def test_clean_scans_are_present_in_both_manifests(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(), repo_root)

    for manifest in _read_manifests(repo_root):
        assert isinstance(manifest, dict)

        assert "license_scan" in manifest
        assert manifest["license_scan"] is not None
        assert isinstance(manifest["license_scan"], dict)
        assert manifest["license_scan"] == _clean_license_scan_result()

        assert "secret_scan" in manifest
        assert manifest["secret_scan"] is not None
        assert isinstance(manifest["secret_scan"], dict)
        assert manifest["secret_scan"] == _clean_secret_scan_result()


def test_clean_scans_keep_their_not_flagged_verdicts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(), repo_root)

    for manifest in _read_manifests(repo_root):
        license_scan = manifest["license_scan"]
        secret_scan = manifest["secret_scan"]
        assert license_scan["blocked"] is False
        assert license_scan["matches"] == []
        assert secret_scan["flagged"] is False
        assert secret_scan["matches"] == []