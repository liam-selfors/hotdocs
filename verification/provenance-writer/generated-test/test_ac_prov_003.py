# hotdocs-criterion: sha256:a5b7f0c42f26c13c50c73eb4e1f8c876fdeee7544d919bed8706c4d5ccc3b87e
"""AC-PROV-003: gate_versions holds exactly the gates' own reported values, unmodified.

Given reported versions from cache-manager, criterion-compiler, and
license-scanner, when write_provenance runs, then gate_versions contains
exactly those three reported values, unmodified (R-PROV-003).
"""

import copy
import json
from pathlib import Path

import pytest

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# Two independent sets of reported versions: an implementation that invents
# or hardcodes any value cannot match both. The values deliberately carry
# build metadata, suffixes and mixed case that a normalizing writer might
# alter.
REPORTED_SETS = [
    {
        "cache_manager": "cache-manager@7.3.1+b41e9c",
        "criterion_compiler": "criterion-compiler@2.9.4-rc.1",
        "license_scanner": "license_scanner@4.0.7+9f2c41ab07de",
    },
    {
        "cache_manager": "cache-manager@0.0.1-Local.Build",
        "criterion_compiler": "criterion-compiler@11.0.0+sealed.AbC",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    },
]


def _inputs(component_id, gate_versions):
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:" + "1" * 64,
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
            "component_id": component_id,
            "gate_version": gate_versions["license_scanner"],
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


@pytest.mark.parametrize("reported", REPORTED_SETS)
def test_gate_versions_are_exactly_the_reported_values(tmp_path, reported):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    component_id = "comp-gatevers"
    slug = "gatevers"

    expected = copy.deepcopy(reported)
    inputs = _inputs(component_id, copy.deepcopy(reported))

    provenance_writer.write_provenance(component_id, inputs, repo_root)

    gen_manifest = repo_root / "gen" / slug / ".provenance.json"
    ver_manifest = repo_root / "verification" / slug / ".provenance.json"
    assert gen_manifest.is_file(), "missing " + str(gen_manifest)
    assert ver_manifest.is_file(), "missing " + str(ver_manifest)

    for path in (gen_manifest, ver_manifest):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert "gate_versions" in manifest
        gate_versions = manifest["gate_versions"]
        assert isinstance(gate_versions, dict)
        # Exactly those three reported values: no key added, none dropped,
        # no value altered.
        assert set(gate_versions.keys()) == set(expected.keys())
        for key, value in expected.items():
            assert isinstance(gate_versions[key], str)
            assert gate_versions[key] == value, (
                str(path) + ": gate_versions[" + repr(key) + "] is "
                + repr(gate_versions[key]) + ", reported " + repr(value)
            )
        assert gate_versions == expected

    # Both manifests are byte-identical.
    assert gen_manifest.read_bytes() == ver_manifest.read_bytes()