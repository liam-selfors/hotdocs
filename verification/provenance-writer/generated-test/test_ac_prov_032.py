# hotdocs-criterion: sha256:5e3a4cfa51026798891a867d5016f04ab5e0e00a0dd0c762397433eb749d5e47
"""AC-PROV-032 (covers R-PROV-027): every manifest write_provenance writes
carries indirect_code and testing_hash copied unchanged from the inputs, or
null when absent, and validates against schemas/manifest.schema.json."""

import json
from pathlib import Path

import provenance_writer


LEDGER_HASH = "sha256:" + "l"
TESTING_HASH = "sha256:" + "t"


def _minimal_inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _manifest_paths(repo_root):
    return [
        Path(repo_root) / "gen" / "foo" / ".provenance.json",
        Path(repo_root) / "verification" / "foo" / ".provenance.json",
    ]


def _read_manifests(repo_root):
    manifests = []
    for path in _manifest_paths(repo_root):
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_indirect_code_and_testing_hash_copied_unchanged(tmp_path, asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    repo_root = tmp_path / "with"
    repo_root.mkdir()

    inputs = _minimal_inputs()
    inputs["indirect_code"] = {"ledger": LEDGER_HASH}
    inputs["testing_hash"] = TESTING_HASH

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    manifests = _read_manifests(repo_root)
    assert len(manifests) == 2
    for manifest in manifests:
        assert "indirect_code" in manifest
        assert "testing_hash" in manifest
        assert manifest["indirect_code"] == {"ledger": LEDGER_HASH}
        assert manifest["testing_hash"] == TESTING_HASH
        assert run("validate", [manifest]) == []


def test_indirect_code_and_testing_hash_null_when_absent(tmp_path, asset_runner):
    run = asset_runner("schemas/manifest.schema.json")
    repo_root = tmp_path / "without"
    repo_root.mkdir()

    inputs = _minimal_inputs()
    assert "indirect_code" not in inputs
    assert "testing_hash" not in inputs

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    manifests = _read_manifests(repo_root)
    assert len(manifests) == 2
    for manifest in manifests:
        assert "indirect_code" in manifest
        assert "testing_hash" in manifest
        assert manifest["indirect_code"] is None
        assert manifest["testing_hash"] is None
        assert run("validate", [manifest]) == []