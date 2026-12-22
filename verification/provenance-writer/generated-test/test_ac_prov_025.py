# hotdocs-criterion: sha256:b6a5e8d1d0e9ba2b060cde115e80f882a48e1d5830030b11293b76ee4070df66
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def base_inputs():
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


def read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / SLUG / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_spec_bundle_parts_copied_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = base_inputs()
    inputs["spec_bundle_parts"] = {"spec": "sha256:s", "dependency_code": "sha256:d"}

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] == {
            "spec": "sha256:s",
            "dependency_code": "sha256:d",
        }


def test_spec_bundle_parts_absent_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = base_inputs()
    assert "spec_bundle_parts" not in inputs

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None


def test_spec_bundle_parts_null_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = base_inputs()
    inputs["spec_bundle_parts"] = None

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None