# hotdocs-criterion: sha256:c495f89d625bdc5f750641444ebe7d8d391b814c369c69330f7032cb26c04cf2
"""AC-PROV-019: write_sealed_provenance validates before writing, never invents.

Covers: R-PROV-019
"""

import copy
import json
from pathlib import Path

import pytest

import provenance_writer
from provenance_writer import InvalidSealedInputError, write_sealed_provenance


SOURCE_HASH = "sha256:" + "a" * 64


def _valid_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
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
        "overall": "pass",
    }


def _valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": SOURCE_HASH,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _valid_report(),
    }


def _existing_manifest_doc():
    return {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "b" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
        "written_at": "2026-11-02T00:00:00Z",
    }


def _set(key, value):
    def mutate(inputs):
        inputs[key] = value
        return "comp-foo"
    return mutate


def _empty_criteria(inputs):
    inputs["verification_report"]["criteria"] = []
    return "comp-foo"


def _component_id_mismatch(inputs):
    return "comp-bar"


def _missing_source_hash(inputs):
    del inputs["source_hash"]
    return "comp-foo"


CASES = [
    ("source_path_escape", _set("source_path", "../escape/")),
    ("source_path_gen", _set("source_path", "gen/foo/")),
    ("source_path_absolute", _set("source_path", "/abs/path/")),
    ("owners_empty", _set("owners", [])),
    ("owner_uppercase", _set("owners", ["Alice"])),
    ("source_hash_short", _set("source_hash", "sha256:abc")),
    ("verifier_version_bad", _set("verifier_version", "v2")),
    ("criteria_empty", _empty_criteria),
    ("component_id_mismatch", _component_id_mismatch),
    ("source_hash_missing", _missing_source_hash),
]


@pytest.mark.parametrize("name,mutate", CASES, ids=[c[0] for c in CASES])
def test_invalid_input_raises_and_leaves_existing_manifest(tmp_path, name, mutate):
    repo_root = tmp_path / "repo"
    manifest_dir = repo_root / "pipeline" / "foo"
    manifest_dir.mkdir(parents=True)
    manifest_path = manifest_dir / ".sealed-provenance.json"
    manifest_path.write_bytes(
        (json.dumps(_existing_manifest_doc(), indent=2) + "\n").encode("utf-8")
    )
    before = manifest_path.read_bytes()

    inputs = copy.deepcopy(_valid_inputs())
    component_id = mutate(inputs)

    with pytest.raises(InvalidSealedInputError):
        write_sealed_provenance(component_id, inputs, repo_root)

    assert manifest_path.read_bytes() == before

    # Nothing written at the other places the bad inputs point to.
    assert not (tmp_path / "escape").exists()
    assert not (repo_root / "gen" / "foo" / ".sealed-provenance.json").exists()
    files = sorted(p for p in repo_root.rglob("*") if p.is_file())
    assert files == [manifest_path]


def test_pass_overall_with_failed_entry_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    inputs = copy.deepcopy(_valid_inputs())
    inputs["verification_report"]["criteria"][1]["result"] = "fail"
    inputs["verification_report"]["requirement_results"]["R-FOO-002"] = "fail"
    assert inputs["verification_report"]["overall"] == "pass"

    with pytest.raises(InvalidSealedInputError):
        write_sealed_provenance("comp-foo", inputs, repo_root)

    assert not (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").exists()
    files = [p for p in repo_root.rglob("*") if p.is_file()]
    assert files == []