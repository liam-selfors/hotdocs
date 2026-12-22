# hotdocs-criterion: sha256:5b6e9948139da1f9ed219c8bfbdb3a6a6765eb5f622e2ece3136a9d1de3a49c2
"""AC-PROV-003: gate_versions holds exactly the reported versions, unmodified.

Given reported versions from cache-manager, criterion-compiler, and
license-scanner, when write_provenance runs, then gate_versions contains
exactly those three reported values, unmodified.
"""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _reported_gate_versions():
    # Each value is exactly what that gate reported: deliberately varied
    # (build metadata, pre-release suffix, mixed case) so any normalization,
    # truncation or substitution by the writer would be visible.
    return {
        "cache_manager": "cache-manager@1.7.3",
        "compiler": "criterion-compiler@2.11.0+Sealed.Build-7",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    }


def _inputs(gate_versions):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": gate_versions,
    }


def _read_manifest(path):
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_gate_versions_are_exactly_the_reported_values(tmp_path):
    repo_root = Path(tmp_path)
    reported = _reported_gate_versions()
    expected = copy.deepcopy(reported)

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(reported), repo_root)

    gen_manifest = _read_manifest(repo_root / "gen" / SLUG / ".provenance.json")
    ver_manifest = _read_manifest(
        repo_root / "verification" / SLUG / ".provenance.json"
    )

    for manifest in (gen_manifest, ver_manifest):
        assert "gate_versions" in manifest
        gate_versions = manifest["gate_versions"]
        assert isinstance(gate_versions, dict)
        # Exactly those three keys: nothing invented, nothing dropped.
        assert sorted(gate_versions.keys()) == sorted(expected.keys())
        # Each value unmodified.
        for key, value in expected.items():
            assert gate_versions[key] == value
        assert gate_versions == expected

    # The writer never mutates what it was handed.
    assert reported == expected


def test_gate_versions_follow_different_reported_values(tmp_path):
    # Different reports give different gate_versions: the values come from
    # the inputs, never hardcoded in the writer.
    repo_root = Path(tmp_path)
    reported = {
        "cache_manager": "cache-manager@9.0.1",
        "compiler": "criterion-compiler@0.0.42",
        "license_scanner": "license_scanner@4.0.3+" + "a" * 12,
    }
    expected = copy.deepcopy(reported)

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(reported), repo_root)

    for path in (
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ):
        manifest = _read_manifest(path)
        assert manifest["gate_versions"] == expected