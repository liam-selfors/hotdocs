# hotdocs-criterion: sha256:918fd9f3f2b99858a079729cecb095f0d1e223ad55c1dc4b629ccd7af436f317
import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _clean_license_scan():
    return {
        "component_id": "comp-foo",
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


def _clean_secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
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
            "spec_bundle_hash": None,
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
        "gate_versions": {},
    }


def test_ac_prov_007_clean_scans_are_still_recorded(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    license_scan = _clean_license_scan()
    secret_scan = _clean_secret_scan()
    expected_license = json.loads(json.dumps(license_scan))
    expected_secret = json.loads(json.dumps(secret_scan))

    result = provenance_writer.write_provenance(
        "comp-foo", _inputs(license_scan, secret_scan), repo_root
    )
    assert result is None

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(manifest, dict)

        assert "license_scan" in manifest
        assert "secret_scan" in manifest
        assert manifest["license_scan"] is not None
        assert manifest["secret_scan"] is not None
        assert isinstance(manifest["license_scan"], dict)
        assert isinstance(manifest["secret_scan"], dict)

        # Content is the producers': the clean results, copied as given.
        assert manifest["license_scan"] == expected_license
        assert manifest["secret_scan"] == expected_secret
        assert manifest["license_scan"]["blocked"] is False
        assert manifest["license_scan"]["matches"] == []
        assert manifest["secret_scan"]["flagged"] is False
        assert manifest["secret_scan"]["matches"] == []

    assert paths[0].read_bytes() == paths[1].read_bytes()