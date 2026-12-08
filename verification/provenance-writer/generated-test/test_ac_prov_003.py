# hotdocs-criterion: sha256:eb3a869dac681be79160f545ab0876a28f4759bd973166bb1349edc960354e2f
import json
from pathlib import Path

import provenance_writer


CACHE_MANAGER_VERSION = "cache-manager@1.2.3+odd.Build_7"
CRITERION_COMPILER_VERSION = "compiler@0.9.1-rc.2+9f2c41ab07de"
LICENSE_SCANNER_VERSION = "license_scanner@4.0.0-no-reference-corpus"


def _reported_gate_versions():
    return {
        "cache_manager": CACHE_MANAGER_VERSION,
        "compiler": CRITERION_COMPILER_VERSION,
        "license_scanner": LICENSE_SCANNER_VERSION,
    }


def _inputs(gate_versions):
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": gate_versions,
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


def test_ac_prov_003_gate_versions_are_the_reported_values_unmodified(tmp_path):
    repo_root = Path(tmp_path)
    reported = _reported_gate_versions()
    expected = dict(reported)

    provenance_writer.write_provenance("comp-foo", _inputs(reported), repo_root)

    for manifest in _read_manifests(repo_root):
        gate_versions = manifest["gate_versions"]
        assert isinstance(gate_versions, dict)
        # Exactly those three reported values, nothing added or dropped.
        assert gate_versions == expected
        assert len(gate_versions) == 3
        # Each value unmodified, byte for byte.
        assert gate_versions["cache_manager"] == CACHE_MANAGER_VERSION
        assert gate_versions["compiler"] == CRITERION_COMPILER_VERSION
        assert gate_versions["license_scanner"] == LICENSE_SCANNER_VERSION
        assert sorted(gate_versions.values()) == sorted(
            [CACHE_MANAGER_VERSION, CRITERION_COMPILER_VERSION, LICENSE_SCANNER_VERSION]
        )


def test_ac_prov_003_gate_versions_follow_input_not_hardcoded(tmp_path):
    # A second, different set of reported versions must be reflected too,
    # proving the writer copies what it is handed rather than inventing values.
    repo_root = Path(tmp_path)
    reported = {
        "cache_manager": "cache-manager@7.7.7",
        "compiler": "compiler@3.1.4",
        "license_scanner": "license_scanner@4.0.12+0123456789ab",
    }

    provenance_writer.write_provenance("comp-foo", _inputs(dict(reported)), repo_root)

    for manifest in _read_manifests(repo_root):
        assert manifest["gate_versions"] == reported