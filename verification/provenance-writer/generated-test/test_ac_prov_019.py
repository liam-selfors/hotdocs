# hotdocs-criterion: sha256:dc6d040adcb44cc06acbf980ca121f919d5ad83aaf6902e6cd99012b7cb595ec
import copy
import json
from pathlib import Path

import pytest

import provenance_writer
from provenance_writer import InvalidSealedInputError, write_sealed_provenance


HASH = "sha256:" + "a" * 64


def _report(overall="pass", criteria=None):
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
        "source_hash": HASH,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _report(),
    }


def _existing_manifest_bytes():
    doc = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "b" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
        "written_at": "2026-01-01T00:00:00Z",
    }
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def _with(**changes):
    inputs = _valid_inputs()
    inputs.update(changes)
    return inputs


def _without(key):
    inputs = _valid_inputs()
    del inputs[key]
    return inputs


INVALID_CASES = [
    ("source_path_escape", "comp-foo", lambda: _with(source_path="../escape/")),
    ("source_path_gen", "comp-foo", lambda: _with(source_path="gen/foo/")),
    ("source_path_absolute", "comp-foo", lambda: _with(source_path="/abs/path/")),
    ("owners_empty", "comp-foo", lambda: _with(owners=[])),
    ("owner_uppercase", "comp-foo", lambda: _with(owners=["Alice"])),
    ("source_hash_short", "comp-foo", lambda: _with(source_hash="sha256:abc")),
    ("verifier_version_bad", "comp-foo", lambda: _with(verifier_version="v2")),
    ("report_no_criteria", "comp-foo",
     lambda: _with(verification_report=_report(overall="fail", criteria=[]))),
    ("component_id_mismatch", "comp-bar", lambda: _valid_inputs()),
    ("source_hash_missing", "comp-foo", lambda: _without("source_hash")),
]


def _all_files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def test_valid_inputs_are_accepted_control(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_sealed_provenance("comp-foo", _valid_inputs(), repo_root)
    target = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert target.is_file()
    doc = json.loads(target.read_text(encoding="utf-8"))
    assert doc["component_id"] == "comp-foo"


@pytest.mark.parametrize(
    "name,component_id,make_inputs",
    INVALID_CASES,
    ids=[c[0] for c in INVALID_CASES],
)
def test_invalid_input_raises_and_leaves_existing_manifest_untouched(
    tmp_path, name, component_id, make_inputs
):
    repo_root = tmp_path / "repo"
    manifest_dir = repo_root / "pipeline" / "foo"
    manifest_dir.mkdir(parents=True)
    manifest = manifest_dir / ".sealed-provenance.json"
    original = _existing_manifest_bytes()
    manifest.write_bytes(original)
    files_before = _all_files(repo_root)

    inputs = make_inputs()
    with pytest.raises(InvalidSealedInputError):
        write_sealed_provenance(component_id, inputs, repo_root)

    assert manifest.read_bytes() == original
    assert _all_files(repo_root) == files_before
    # The escaping path must not have been written outside repo_root either.
    assert not (tmp_path / "escape" / ".sealed-provenance.json").exists()
    assert not (repo_root / "gen" / "foo" / ".sealed-provenance.json").exists()


def test_all_invalid_calls_in_sequence_leave_manifest_bytes_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    manifest_dir = repo_root / "pipeline" / "foo"
    manifest_dir.mkdir(parents=True)
    manifest = manifest_dir / ".sealed-provenance.json"
    original = _existing_manifest_bytes()
    manifest.write_bytes(original)

    for name, component_id, make_inputs in INVALID_CASES:
        with pytest.raises(InvalidSealedInputError):
            write_sealed_provenance(component_id, make_inputs(), repo_root)
        assert manifest.read_bytes() == original, name


def test_pass_overall_with_failing_entry_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
    ]
    inputs = _with(verification_report=_report(overall="pass", criteria=criteria))

    with pytest.raises(InvalidSealedInputError):
        write_sealed_provenance("comp-foo", inputs, repo_root)

    assert not (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").exists()
    assert _all_files(repo_root) == []