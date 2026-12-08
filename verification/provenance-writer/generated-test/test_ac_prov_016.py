# hotdocs-criterion: sha256:6f92849ff28bdd1bea4150a52b437d2b9c1b242108e9443a92903c90e34b84a1
"""AC-PROV-016: nested scan results given as plain-attribute objects
(types.SimpleNamespace, or any object exposing fields as attributes) are
converted from their public, non-callable attributes into the manifest."""

import json
import types

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _manifest_paths(repo_root):
    return [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]


def _read_manifests(repo_root):
    manifests = []
    for path in _manifest_paths(repo_root):
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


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


def _license_fields():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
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
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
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
            {
                "rule_id": "AWS Access Key",
                "file": "verification/foo/test_x.py",
                "line": 3,
            }
        ],
        "unused_allowlist_entries": [
            {"file": "verification/foo/old.py", "type": "AWS Access Key"}
        ],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def test_simplenamespace_scan_results_are_written_field_for_field(tmp_path):
    license_fields = _license_fields()
    secret_fields = _secret_fields()
    license_ns = types.SimpleNamespace(**_license_fields())
    secret_ns = types.SimpleNamespace(**_secret_fields())

    # Must not raise.
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(license_ns, secret_ns), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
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
        self._cache = {"hidden": 1}

    def describe(self):
        return "a license scan result"


def test_plain_object_converted_from_public_non_callable_attributes(tmp_path):
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(_LicenseObject(), {}), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        license_scan = manifest["license_scan"]
        assert isinstance(license_scan, dict)
        assert "blocked" in license_scan
        assert license_scan["blocked"] is True
        assert "describe" not in license_scan
        assert "_cache" not in license_scan