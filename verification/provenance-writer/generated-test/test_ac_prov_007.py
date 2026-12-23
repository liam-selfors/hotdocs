# hotdocs-criterion: sha256:7fe6cdf6154ff277565af261825683fe6e4a71a1b2f4b2215eef12c9d550cbca
"""AC-PROV-007: license_scan and secret_scan are always populated (R-PROV-007).

Given a clean LicenseScanResult and a clean SecretScanResult,
when write_provenance runs,
then both license_scan and secret_scan are present in the manifest, even
though neither flagged anything.
"""

import json
from pathlib import Path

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
            "files": {},
            "model_call_error": None,
            "refused": None,
        },
        "verification_report": None,
        "license_scan_result": license_scan,
        "secret_scan_result": secret_scan,
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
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


def test_clean_scans_are_still_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    license_scan = _clean_license_scan()
    secret_scan = _clean_secret_scan()

    result = provenance_writer.write_provenance(
        "comp-foo", _inputs(license_scan, secret_scan), repo_root
    )
    assert result is None

    for manifest in _read_manifests(repo_root):
        assert "license_scan" in manifest
        assert "secret_scan" in manifest

        recorded_license = manifest["license_scan"]
        recorded_secret = manifest["secret_scan"]

        assert recorded_license is not None
        assert recorded_secret is not None
        assert isinstance(recorded_license, dict)
        assert isinstance(recorded_secret, dict)

        # Populated with the producers' content, not an empty placeholder.
        assert recorded_license == license_scan
        assert recorded_secret == secret_scan

        # And they really are the clean results: nothing flagged.
        assert field(recorded_license, "blocked") is False
        assert field(recorded_license, "matches") == []
        assert field(recorded_secret, "flagged") is False
        assert field(recorded_secret, "matches") == []


def test_clean_minimal_scans_are_still_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # The spec's minimal valid call: scan results of {} are clean results too.
    provenance_writer.write_provenance("comp-foo", _inputs({}, {}), repo_root)

    for manifest in _read_manifests(repo_root):
        assert "license_scan" in manifest
        assert "secret_scan" in manifest
        assert manifest["license_scan"] == {}
        assert manifest["secret_scan"] == {}