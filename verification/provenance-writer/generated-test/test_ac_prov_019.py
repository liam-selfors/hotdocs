# hotdocs-criterion: sha256:106173e3821411df57a542e57f4b7edaaf9c0d3272a50b519337a3750dbad201
"""AC-PROV-019: write_sealed_provenance validates before writing, never invents.

Every invalid input raises InvalidSealedInputError and leaves any existing
sealed manifest (and everything else on disk) untouched; a report whose
overall is "pass" but holds a failing entry raises and writes nothing.
"""

import copy
import json
from pathlib import Path

import pytest

import provenance_writer


VALID_HASH = "sha256:" + "0" * 64


def _report(criteria=None, overall="pass"):
    if criteria is None:
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ]
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": VALID_HASH,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _report(),
    }


EXISTING_MANIFEST = {
    "kind": "sealed-provenance",
    "version": 1,
    "component_id": "comp-foo",
    "owners": ["pipeline-team"],
    "source_path": "pipeline/foo/",
    "source_hash": "sha256:" + "1" * 64,
    "verifier_version": "verifier-orchestrator@1.0.0",
    "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
    "written_at": "2026-01-01T00:00:00Z",
}


def _snapshot(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _with(key, value):
    def build():
        inputs = _valid_inputs()
        inputs[key] = value
        return "comp-foo", inputs
    return build


def _without(key):
    def build():
        inputs = _valid_inputs()
        del inputs[key]
        return "comp-foo", inputs
    return build


def _component_arg(component_id):
    def build():
        return component_id, _valid_inputs()
    return build


INVALID_CASES = [
    ("source_path_escape", _with("source_path", "../escape/")),
    ("source_path_gen", _with("source_path", "gen/foo/")),
    ("source_path_absolute", _with("source_path", "/abs/path/")),
    ("owners_empty", _with("owners", [])),
    ("owner_uppercase", _with("owners", ["Alice"])),
    ("source_hash_short", _with("source_hash", "sha256:abc")),
    ("verifier_version_bad", _with("verifier_version", "v2")),
    ("report_no_criteria", _with("verification_report", _report(criteria=[]))),
    ("component_id_mismatch", _component_arg("comp-bar")),
    ("source_hash_missing", _without("source_hash")),
]


def test_valid_inputs_are_written(tmp_path):
    # Positive control: the base inputs used below are themselves valid.
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    provenance_writer.write_sealed_provenance("comp-foo", _valid_inputs(), repo_root)
    manifest_path = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert manifest_path.is_file()
    written = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert written["component_id"] == "comp-foo"
    assert written["source_hash"] == VALID_HASH


@pytest.mark.parametrize("name,build", INVALID_CASES, ids=[c[0] for c in INVALID_CASES])
def test_invalid_input_raises_and_leaves_existing_manifest(tmp_path, name, build):
    repo_root = tmp_path / "repo"
    manifest_dir = repo_root / "pipeline" / "foo"
    manifest_dir.mkdir(parents=True)
    manifest_path = manifest_dir / ".sealed-provenance.json"
    original_bytes = (json.dumps(EXISTING_MANIFEST, indent=2) + "\n").encode("utf-8")
    manifest_path.write_bytes(original_bytes)

    before = _snapshot(tmp_path)

    component_id, inputs = build()
    inputs_copy = copy.deepcopy(inputs)

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo_root)

    assert manifest_path.read_bytes() == original_bytes
    assert _snapshot(tmp_path) == before
    assert not (tmp_path / "escape" / ".sealed-provenance.json").exists()
    assert not (repo_root / "gen" / "foo" / ".sealed-provenance.json").exists()
    assert inputs == inputs_copy


def test_pass_overall_with_failing_entry_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    inputs = _valid_inputs()
    inputs["verification_report"] = _report(
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
        ],
        overall="pass",
    )

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)

    assert not (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").exists()
    assert [p for p in repo_root.rglob("*") if p.is_file()] == []