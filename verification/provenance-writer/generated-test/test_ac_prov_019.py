# hotdocs-criterion: sha256:7bfec40e264b1f56dad013ba886e333ebb4e42e84c30112990c4447cae24745b
"""AC-PROV-019: write_sealed_provenance validates before writing, never invents.

Each invalid input raises InvalidSealedInputError and leaves any existing
sealed provenance manifest byte-for-byte unchanged; a report whose overall
is "pass" while one criterion failed is rejected with nothing written.
"""

import copy
import json
from pathlib import Path

import pytest

import provenance_writer


COMPONENT_ID = "comp-foo"
SOURCE_PATH = "pipeline/foo/"
MANIFEST_REL = Path("pipeline") / "foo" / ".sealed-provenance.json"


def _report(criteria=None, overall="pass"):
    if criteria is None:
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ]
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": {c["covers"]: c["result"] for c in criteria},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _valid_inputs():
    return {
        "component_id": COMPONENT_ID,
        "owners": ["pipeline-team"],
        "source_path": SOURCE_PATH,
        "source_hash": "sha256:" + "0" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _report(),
    }


def _existing_manifest_bytes():
    doc = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": COMPONENT_ID,
        "owners": ["pipeline-team"],
        "source_path": SOURCE_PATH,
        "source_hash": "sha256:" + "1" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
        "written_at": "2026-01-01T00:00:00Z",
    }
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def _snapshot(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _with(**changes):
    inputs = _valid_inputs()
    inputs.update(changes)
    return inputs


def _without(key):
    inputs = _valid_inputs()
    del inputs[key]
    return inputs


# (case id, component_id argument, inputs)
INVALID_CASES = [
    ("source_path-escape", COMPONENT_ID, _with(source_path="../escape/")),
    ("source_path-gen", COMPONENT_ID, _with(source_path="gen/foo/")),
    ("source_path-absolute", COMPONENT_ID, _with(source_path="/abs/path/")),
    ("owners-empty", COMPONENT_ID, _with(owners=[])),
    ("owner-uppercase", COMPONENT_ID, _with(owners=["Alice"])),
    ("source_hash-short", COMPONENT_ID, _with(source_hash="sha256:abc")),
    ("verifier_version-bad", COMPONENT_ID, _with(verifier_version="v2")),
    ("report-no-criteria", COMPONENT_ID, _with(verification_report=_report(criteria=[]))),
    ("component_id-mismatch", "comp-bar", _valid_inputs()),
    ("source_hash-missing", COMPONENT_ID, _without("source_hash")),
]


@pytest.fixture
def layout(tmp_path):
    outer = tmp_path
    repo_root = outer / "repo"
    manifest = repo_root / MANIFEST_REL
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(_existing_manifest_bytes())
    return outer, repo_root, manifest


@pytest.mark.parametrize(
    "component_id, inputs",
    [(c[1], c[2]) for c in INVALID_CASES],
    ids=[c[0] for c in INVALID_CASES],
)
def test_invalid_input_raises_and_leaves_existing_manifest_untouched(layout, component_id, inputs):
    outer, repo_root, manifest = layout
    before = _snapshot(outer)
    original = manifest.read_bytes()

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, copy.deepcopy(inputs), repo_root)

    assert manifest.read_bytes() == original
    assert _snapshot(outer) == before
    assert not (outer / "escape" / ".sealed-provenance.json").exists()
    assert not (repo_root / "gen" / "foo" / ".sealed-provenance.json").exists()
    assert not Path("/abs/path/.sealed-provenance.json").exists()


def test_overall_pass_with_failed_criterion_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _report(
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
        ],
        overall="pass",
    )
    inputs = _with(verification_report=report)

    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(COMPONENT_ID, inputs, repo_root)

    assert not (repo_root / MANIFEST_REL).exists()
    assert _snapshot(tmp_path) == {}


def test_control_valid_inputs_are_accepted(tmp_path):
    # The invalid cases above each differ from these inputs in one field only,
    # so a writer that rejected everything would not satisfy the criterion.
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_sealed_provenance(COMPONENT_ID, _valid_inputs(), repo_root)

    written = repo_root / MANIFEST_REL
    assert written.is_file()
    doc = json.loads(written.read_text(encoding="utf-8"))
    assert doc["component_id"] == COMPONENT_ID
    assert doc["source_path"] == SOURCE_PATH