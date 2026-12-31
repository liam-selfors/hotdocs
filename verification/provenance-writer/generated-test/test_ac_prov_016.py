# hotdocs-criterion: sha256:fe049938f06b296137b146a9300c0bfdca66792f75d80965166e3b502ebd56d0
"""AC-PROV-016: nested scan results given as plain-attribute objects
(types.SimpleNamespace, or any object exposing fields as attributes)
are converted from their public, non-callable attributes."""

import json
import types
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _license_fields():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+" + "a" * 12,
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.55,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [
            {
                "reference_id": "ref-123",
                "license_family": "gpl-3.0",
                "risk_tier": "high",
                "score": 0.55,
            }
        ],
        "notified": True,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_fields():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": True,
        "matches": [
            {
                "rule_id": "AWS Access Key",
                "risk_tier": "high",
                "file": "gen/foo/config.py",
                "line": 12,
            }
        ],
        "allowed": [
            {"rule_id": "AWS Access Key", "file": "verification/foo/test_x.py", "line": 3}
        ],
        "digests": [
            {
                "rule_id": "Hex High Entropy String",
                "file": "verification/foo/generated-test/test_ac_foo_005.py",
                "line": 68,
            }
        ],
        "unused_allowlist_entries": [
            {"file": "verification/foo/old.py", "type": "AWS Access Key"}
        ],
        "notified": True,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _inputs(license_scan_result, secret_scan_result):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    paths = [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for p in paths:
        assert p.is_file(), "manifest not written at " + str(p)
        manifests.append(json.loads(p.read_text(encoding="utf-8")))
    return manifests


def test_simplenamespace_scan_results_are_written_with_every_field(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    license_fields = _license_fields()
    secret_fields = _secret_fields()
    license_ns = types.SimpleNamespace(**license_fields)
    secret_ns = types.SimpleNamespace(**secret_fields)

    # Must not raise.
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(license_ns, secret_ns), repo_root
    )

    for manifest in _read_manifests(repo_root):
        license_scan = manifest["license_scan"]
        secret_scan = manifest["secret_scan"]
        assert isinstance(license_scan, dict)
        assert isinstance(secret_scan, dict)
        for name, value in license_fields.items():
            assert name in license_scan, "license_scan lacks " + name
            assert license_scan[name] == value, "license_scan." + name
        for name, value in secret_fields.items():
            assert name in secret_scan, "secret_scan lacks " + name
            assert secret_scan[name] == value, "secret_scan." + name


class _LicenseObject:
    def __init__(self):
        self.blocked = True
        self._cache = {"k": "v"}

    def describe(self):
        return "license scan"


def test_plain_object_keeps_public_fields_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    license_obj = _LicenseObject()
    secret_ns = types.SimpleNamespace(**_secret_fields())

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(license_obj, secret_ns), repo_root
    )

    for manifest in _read_manifests(repo_root):
        license_scan = manifest["license_scan"]
        assert isinstance(license_scan, dict)
        assert "blocked" in license_scan
        assert license_scan["blocked"] is True
        assert "describe" not in license_scan
        assert "_cache" not in license_scan