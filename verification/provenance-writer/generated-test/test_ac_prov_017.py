# hotdocs-criterion: sha256:654b73f9e1dd8e92d74d64267b0050a5b9d112e41817e1a895453ad95d3ff77c
import dataclasses
import json
from pathlib import Path

import provenance_writer


DOCUMENTED_FIELDS = (
    "component_id",
    "generation_result",
    "verification_report",
    "license_scan_result",
    "secret_scan_result",
    "provenance_hit",
    "attempts",
    "attempt_history",
    "gate_versions",
    "spec_bundle_parts",
    "indirect_code",
    "testing_hash",
)


def _hash(ch):
    return "sha256:" + ch * 64


def _build_inputs():
    cls = provenance_writer.ProvenanceInputs
    return cls(
        component_id="comp-foo",
        generation_result={
            "component_id": "comp-foo",
            "spec_bundle_hash": _hash("a"),
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "network", "message": "down"},
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        verification_report=None,
        license_scan_result={},
        secret_scan_result={},
        provenance_hit=False,
        attempts=2,
        attempt_history=[
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        gate_versions={"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        spec_bundle_parts={"spec": _hash("b"), "dependency_code": _hash("c")},
        indirect_code={"ledger-modeler": _hash("d")},
        testing_hash=_hash("e"),
    )


def test_provenance_inputs_is_a_real_dataclass_constructible_by_keyword():
    assert hasattr(provenance_writer, "ProvenanceInputs")
    cls = getattr(provenance_writer, "ProvenanceInputs")
    assert isinstance(cls, type)
    assert dataclasses.is_dataclass(cls)

    field_names = {f.name for f in dataclasses.fields(cls)}
    for name in DOCUMENTED_FIELDS:
        assert name in field_names, name

    inputs = _build_inputs()
    assert isinstance(inputs, cls)
    assert dataclasses.is_dataclass(inputs)
    assert inputs.component_id == "comp-foo"
    assert inputs.attempts == 2
    assert inputs.testing_hash == _hash("e")


def test_write_provenance_accepts_a_provenance_inputs_instance(tmp_path):
    repo_root = Path(tmp_path)
    inputs = _build_inputs()

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert ver_manifest.is_file()
    assert gen_manifest.read_bytes() == ver_manifest.read_bytes()

    manifest = json.loads(gen_manifest.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["attempts"] == 2
    assert manifest["provenance_hit"] is False
    assert manifest["indirect_code"] == {"ledger-modeler": _hash("d")}
    assert manifest["testing_hash"] == _hash("e")