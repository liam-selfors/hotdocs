# hotdocs-criterion: sha256:1ef47c4b3f309cf43e3c4deb703b3da645745c2475b3142957dee424ec84532c
import json
from pathlib import Path

import pytest

import provenance_writer


VALID_HASH = "sha256:" + "a" * 64
OLD_HASH = "sha256:" + "b" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
        "containment": None,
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


def _existing_manifest_bytes():
    doc = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": OLD_HASH,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
        "written_at": "2026-01-01T00:00:00Z",
    }
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def _with(key, value):
    inputs = _valid_inputs()
    inputs[key] = value
    return inputs


def _without(key):
    inputs = _valid_inputs()
    del inputs[key]
    return inputs


BAD_CASES = [
    ("source_path_escape", "comp-foo", _with("source_path", "../escape/")),
    ("source_path_gen", "comp-foo", _with("source_path", "gen/foo/")),
    ("source_path_absolute", "comp-foo", _with("source_path", "/abs/path/")),
    ("owners_empty", "comp-foo", _with("owners", [])),
    ("owner_uppercase", "comp-foo", _with("owners", ["Alice"])),
    ("source_hash_short", "comp-foo", _with("source_hash", "sha256:abc")),
    ("verifier_version_bad", "comp-foo", _with("verifier_version", "v2")),
    ("criteria_empty", "comp-foo", _with("verification_report", _report(overall="fail", criteria=[]))),
    ("component_id_mismatch", "comp-bar", _valid_inputs()),
    ("source_hash_missing", "comp-foo", _without("source_hash")),
]


@pytest.mark.parametrize(
    "component_id,inputs",
    [(c[1], c[2]) for c in BAD_CASES],
    ids=[c[0] for c in BAD_CASES],
)
def test_invalid_input_raises_and_leaves_existing_manifest(tmp_path, component_id, inputs):
    repo_root = tmp_path / "repo"
    manifest = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    manifest.parent.mkdir(parents=True)
    original = _existing_manifest_bytes()
    manifest.write_bytes(original)

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo_root)

    assert manifest.read_bytes() == original
    assert not (tmp_path / "escape" / ".sealed-provenance.json").exists()
    assert not (repo_root / "gen" / "foo" / ".sealed-provenance.json").exists()
    written = sorted(
        str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()
    )
    assert written == [str(manifest.relative_to(tmp_path))]


def test_overall_pass_with_failed_entry_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _valid_inputs()
    inputs["verification_report"] = _report(
        overall="pass",
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
        ],
    )

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)

    assert not (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").exists()
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_valid_inputs_control_writes_manifest(tmp_path):
    # Control: the same baseline inputs, unaltered, are accepted, so each
    # rejection above is due to the one altered input.
    repo_root = tmp_path / "repo"
    manifest = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(_existing_manifest_bytes())

    provenance_writer.write_sealed_provenance("comp-foo", _valid_inputs(), repo_root)

    doc = json.loads(manifest.read_text(encoding="utf-8"))
    assert field(doc, "component_id") == "comp-foo"
    assert field(doc, "source_hash") == VALID_HASH
    assert field(doc, "characterization") == {
        "overall": "pass",
        "criteria_passed": 2,
        "criteria_total": 2,
    }