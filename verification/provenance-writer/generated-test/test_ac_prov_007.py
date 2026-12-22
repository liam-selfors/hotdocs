# hotdocs-criterion: sha256:b52c4e5bd13d649208eb7298d80711e5610ab4dbd686e8efb3bd03a2c664052c
"""AC-PROV-007 (covers R-PROV-007).

Given a clean LicenseScanResult and a clean SecretScanResult
When write_provenance runs
Then both license_scan and secret_scan are present in the manifest, even
though neither flagged anything.
"""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def clean_license_scan_result():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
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


def clean_secret_scan_result():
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


def make_inputs(license_scan, secret_scan):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "0" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "network", "message": "unreachable"},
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
        "gate_versions": {"license_scanner": "license_scanner@4.0.3+9f2c41ab07de"},
        "spec_bundle_parts": None,
    }


def read_manifests(repo_root):
    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "manifest missing at " + str(gen_path)
    assert ver_path.is_file(), "manifest missing at " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_clean_scans_are_present_in_both_manifests(tmp_path):
    repo_root = Path(tmp_path)
    license_scan = clean_license_scan_result()
    secret_scan = clean_secret_scan_result()
    expected_license = copy.deepcopy(license_scan)
    expected_secret = copy.deepcopy(secret_scan)

    # Sanity: the inputs really are clean.
    assert field(license_scan, "blocked") is False
    assert field(license_scan, "matches") == []
    assert field(secret_scan, "flagged") is False
    assert field(secret_scan, "matches") == []

    result = provenance_writer.write_provenance(
        COMPONENT_ID, make_inputs(license_scan, secret_scan), repo_root
    )
    assert result is None

    for manifest in read_manifests(repo_root):
        assert isinstance(manifest, dict)

        assert "license_scan" in manifest
        assert manifest["license_scan"] is not None
        assert isinstance(manifest["license_scan"], dict)
        assert manifest["license_scan"] == expected_license

        assert "secret_scan" in manifest
        assert manifest["secret_scan"] is not None
        assert isinstance(manifest["secret_scan"], dict)
        assert manifest["secret_scan"] == expected_secret


def test_clean_minimal_empty_scans_are_still_present(tmp_path):
    repo_root = Path(tmp_path)

    provenance_writer.write_provenance(COMPONENT_ID, make_inputs({}, {}), repo_root)

    for manifest in read_manifests(repo_root):
        assert "license_scan" in manifest
        assert manifest["license_scan"] == {}
        assert "secret_scan" in manifest
        assert manifest["secret_scan"] == {}