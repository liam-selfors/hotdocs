# hotdocs-criterion: sha256:25ffd8b504b0f0b9a40b1c3dc38b824e85d82d97d285ba9ed427b22bf16b10cd
import json
import types
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _manifest_paths(repo_root):
    return [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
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


LICENSE_FIELDS = {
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

SECRET_FIELDS = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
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
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}


def test_simplenamespace_scan_results_are_written_with_every_field(tmp_path):
    license_ns = types.SimpleNamespace(**LICENSE_FIELDS)
    secret_ns = types.SimpleNamespace(**SECRET_FIELDS)

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(license_ns, secret_ns), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        license_scan = manifest["license_scan"]
        secret_scan = manifest["secret_scan"]
        assert isinstance(license_scan, dict)
        assert isinstance(secret_scan, dict)
        for name, value in LICENSE_FIELDS.items():
            assert name in license_scan, "license_scan lacks " + name
            assert license_scan[name] == value, name
        for name, value in SECRET_FIELDS.items():
            assert name in secret_scan, "secret_scan lacks " + name
            assert secret_scan[name] == value, name


class _LicenseObject:
    def __init__(self):
        self.blocked = True
        self._cache = {"k": "v"}

    def describe(self):
        return "blocked=" + repr(self.blocked)


def test_plain_object_converted_from_public_non_callable_attributes(tmp_path):
    license_obj = _LicenseObject()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(license_obj, {}), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        license_scan = manifest["license_scan"]
        assert isinstance(license_scan, dict)
        assert "blocked" in license_scan
        assert license_scan["blocked"] is True
        assert "describe" not in license_scan
        assert "_cache" not in license_scan