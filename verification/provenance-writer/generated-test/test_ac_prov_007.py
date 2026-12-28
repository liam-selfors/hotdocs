# hotdocs-criterion: sha256:4549d8c444112f95d3421f06ef9af66b8c242f604eacbd2228576bebb55aff05
"""AC-PROV-007: license_scan and secret_scan are always populated (R-PROV-007).

Given a clean LicenseScanResult and a clean SecretScanResult,
when write_provenance runs,
then both license_scan and secret_scan are present in the manifest, even
though neither flagged anything.
"""

import json

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _clean_license_scan():
    return {
        "component_id": "comp-foo",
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


def _clean_secret_scan():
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


def _inputs(license_scan, secret_scan):
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "b" * 64,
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
        "license_scan_result": license_scan,
        "secret_scan_result": secret_scan,
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"generator": "generator@3.2.0"},
    }


def _read_manifests(repo_root):
    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_clean_scans_are_present_in_manifest(tmp_path):
    license_scan = _clean_license_scan()
    secret_scan = _clean_secret_scan()

    provenance_writer.write_provenance(
        "comp-foo", _inputs(license_scan, secret_scan), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        assert "license_scan" in manifest
        assert "secret_scan" in manifest
        assert manifest["license_scan"] is not None
        assert manifest["secret_scan"] is not None
        assert isinstance(manifest["license_scan"], dict)
        assert isinstance(manifest["secret_scan"], dict)
        # Their content is their producers', even though nothing was flagged.
        assert manifest["license_scan"] == license_scan
        assert manifest["secret_scan"] == secret_scan
        assert manifest["license_scan"]["blocked"] is False
        assert manifest["license_scan"]["matches"] == []
        assert manifest["secret_scan"]["flagged"] is False
        assert manifest["secret_scan"]["matches"] == []


def test_clean_minimal_scans_are_present_in_manifest(tmp_path):
    # Scan results of {} are a valid minimal call; they still appear as objects.
    provenance_writer.write_provenance("comp-foo", _inputs({}, {}), tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert "license_scan" in manifest
        assert "secret_scan" in manifest
        assert manifest["license_scan"] == {}
        assert manifest["secret_scan"] == {}