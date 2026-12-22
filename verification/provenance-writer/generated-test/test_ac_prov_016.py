# hotdocs-criterion: sha256:961b7c847fc36594609c9d038543d64b677f004c48d98e996551184f50cc3188
import json
import types
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
            {
                "rule_id": "AWS Access Key",
                "file": "verification/foo/test_x.py",
                "line": 3,
            }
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


def _inputs(license_scan_result, secret_scan_result):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:abc",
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
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": None,
    }


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / SLUG / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "manifest missing at " + str(gen_path)
    assert ver_path.is_file(), "manifest missing at " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_simple_namespace_scan_results_are_written_with_every_field(tmp_path):
    lic_fields = _license_fields()
    sec_fields = _secret_fields()
    lic = types.SimpleNamespace(**lic_fields)
    sec = types.SimpleNamespace(**sec_fields)

    # Must not raise.
    provenance_writer.write_provenance(COMPONENT_ID, _inputs(lic, sec), tmp_path)

    for manifest in _read_manifests(tmp_path):
        license_scan = manifest["license_scan"]
        secret_scan = manifest["secret_scan"]
        assert isinstance(license_scan, dict)
        assert isinstance(secret_scan, dict)
        for name, value in lic_fields.items():
            assert name in license_scan, "license_scan lacks " + name
            assert license_scan[name] == value, "license_scan." + name
        for name, value in sec_fields.items():
            assert name in secret_scan, "secret_scan lacks " + name
            assert secret_scan[name] == value, "secret_scan." + name


class _LicenseObject:
    def __init__(self):
        self.blocked = True
        self._cache = {"private": "state"}

    def describe(self):
        return "blocked" if self.blocked else "clean"


def test_object_converted_from_public_non_callable_attributes(tmp_path):
    lic = _LicenseObject()
    sec = types.SimpleNamespace(**_secret_fields())

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(lic, sec), tmp_path)

    for manifest in _read_manifests(tmp_path):
        license_scan = manifest["license_scan"]
        assert isinstance(license_scan, dict)
        assert "blocked" in license_scan
        assert license_scan["blocked"] is True
        assert "describe" not in license_scan
        assert "_cache" not in license_scan