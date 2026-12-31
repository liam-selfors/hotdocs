# hotdocs-criterion: sha256:43307749eb20c907573091d9d6a5388758758e1dd9a0ffcfb20b2a7c4f7ebf24
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
    paths = [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_spec_bundle_parts_copied_unchanged(tmp_path):
    parts = {"spec": "sha256:" + "s", "dependency_code": "sha256:" + "d"}
    inputs = base_inputs()
    inputs["spec_bundle_parts"] = dict(parts)

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in read_manifests(tmp_path):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] == {
            "spec": "sha256:s",
            "dependency_code": "sha256:d",
        }


def test_spec_bundle_parts_absent_is_null(tmp_path):
    inputs = base_inputs()
    assert "spec_bundle_parts" not in inputs

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in read_manifests(tmp_path):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None


def test_spec_bundle_parts_explicit_null_is_null(tmp_path):
    inputs = base_inputs()
    inputs["spec_bundle_parts"] = None

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in read_manifests(tmp_path):
        assert "spec_bundle_parts" in manifest
        assert manifest["spec_bundle_parts"] is None