# hotdocs-criterion: sha256:9ab5c901a837668ecbe8174b88f36353bea0f9a6ee9433ac52b52ee49c861565
"""AC-PROV-025 (covers R-PROV-023): the manifest's spec_bundle_parts is
ProvenanceInputs.spec_bundle_parts copied unchanged, or null when absent."""

import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _base_inputs():
    # The valid minimal call from provenance-writer-fixtures.md.
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / SLUG / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    gen_manifest = json.loads(gen_path.read_text(encoding="utf-8"))
    ver_manifest = json.loads(ver_path.read_text(encoding="utf-8"))
    return [gen_manifest, ver_manifest]


def test_spec_bundle_parts_copied_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    spec_hash = "sha256:" + "s"
    dep_hash = "sha256:" + "d"
    inputs = _base_inputs()
    inputs["spec_bundle_parts"] = {"spec": spec_hash, "dependency_code": dep_hash}

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    expected = {"spec": "sha256:" + "s", "dependency_code": "sha256:" + "d"}
    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] == expected


def test_spec_bundle_parts_absent_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _base_inputs()
    assert "spec_bundle_parts" not in inputs

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None


def test_spec_bundle_parts_null_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _base_inputs()
    inputs["spec_bundle_parts"] = None

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None