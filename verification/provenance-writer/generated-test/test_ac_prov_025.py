# hotdocs-criterion: sha256:499bd250a2ba94a67fa6cd02b0087ce05a7d1418945b16f3d67c0a1c05eb4fc8
import json
from pathlib import Path

import provenance_writer


def _inputs(**extra):
    inputs = {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }
    inputs.update(extra)
    return inputs


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    return [
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    ]


def test_spec_bundle_parts_copied_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
    inputs = _inputs(spec_bundle_parts=dict(parts))

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] == {
            "spec": "sha256:s",
            "dependency_code": "sha256:d",
        }


def test_spec_bundle_parts_absent_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _inputs()
    assert "spec_bundle_parts" not in inputs

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None


def test_spec_bundle_parts_explicit_null_is_null(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _inputs(spec_bundle_parts=None)

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    for manifest in _read_manifests(repo_root):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None