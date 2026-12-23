# hotdocs-criterion: sha256:79975e0bf3a9c5930860c5267b1a53e0e41a113f9ec512fdda7a8cc5a91cf075
import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _reported_versions():
    # Each gate's own reported version, as handed to the writer.
    return {
        "cache_manager": "cache-manager@7.3.1+local",
        "compiler": "criterion-compiler@2.4.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    }


def _inputs(gate_versions):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        # The scan result carries its own gate_version string, which differs
        # from the one in gate_versions; the manifest's gate_versions must
        # still be exactly the reported mapping, never derived from elsewhere.
        "license_scan_result": {
            "gate_version": "license_scanner@4.0.9+ffffffffffff",
        },
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": gate_versions,
    }


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / SLUG / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "missing manifest at " + str(gen_path)
    assert ver_path.is_file(), "missing manifest at " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_gate_versions_are_exactly_the_reported_values(tmp_path):
    reported = _reported_versions()
    expected = copy.deepcopy(reported)
    inputs = _inputs(reported)

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)
    assert result is None

    manifests = _read_manifests(tmp_path)
    for manifest in manifests:
        assert "gate_versions" in manifest
        gate_versions = manifest["gate_versions"]
        assert isinstance(gate_versions, dict)
        # Exactly those three, no more, no fewer.
        assert sorted(gate_versions.keys()) == sorted(expected.keys())
        assert len(gate_versions) == 3
        # Each value unmodified, byte for byte.
        for key, value in expected.items():
            assert gate_versions[key] == value
            assert isinstance(gate_versions[key], str)
        assert gate_versions == expected

    # The handed-in mapping itself is left as it was.
    assert reported == expected


def test_gate_versions_follow_whatever_is_reported(tmp_path):
    # A different set of reported values yields that different set,
    # showing nothing is hardcoded in the writer.
    reported = {
        "cache_manager": "cache-manager@0.0.1-rc.9",
        "compiler": "criterion-compiler@11.22.33+abc",
        "license_scanner": "license_scanner@4.0.5+aaaaaaaaaaaa",
    }
    expected = copy.deepcopy(reported)

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(reported), tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert manifest["gate_versions"] == expected