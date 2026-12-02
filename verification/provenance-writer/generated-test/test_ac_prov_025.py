# hotdocs-criterion: sha256:2f3f9d2b855b4b860c5a96748fd97335f39f576ba0743b80c41fe3a1f8724972
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _base_inputs():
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
    paths = [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for p in paths:
        assert p.is_file(), "manifest missing at " + str(p)
        manifests.append(json.loads(p.read_text(encoding="utf-8")))
    return manifests


def test_spec_bundle_parts_copied_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _base_inputs()
    inputs["spec_bundle_parts"] = {"spec": "sha256:s", "dependency_code": "sha256:d"}

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] == {
            "spec": "sha256:s",
            "dependency_code": "sha256:d",
        }


def test_spec_bundle_parts_absent_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _base_inputs()
    assert "spec_bundle_parts" not in inputs

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None


def test_spec_bundle_parts_explicit_null_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _base_inputs()
    inputs["spec_bundle_parts"] = None

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None