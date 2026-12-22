# hotdocs-criterion: sha256:40819cc708ef9c91813320f52d12a202fbbfd437b7fadf1f629f2725661c6987
"""AC-PROV-017: ProvenanceInputs is a real, importable dataclass in
provenance_writer, constructible by keyword with every documented field,
and write_provenance accepts an instance built that way and writes a
manifest without raising (R-PROV-017)."""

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
)


def _documented_kwargs():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "0" * 64,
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
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "model_call_error",
                "retry_feedback": [],
                "error_category": "network",
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        "gate_versions": {"generator": "generator@3.2.0"},
        "spec_bundle_parts": {
            "spec": "sha256:" + "1" * 64,
            "dependency_code": "sha256:" + "2" * 64,
        },
    }


def test_provenance_inputs_is_a_real_dataclass_constructible_by_keyword():
    assert hasattr(provenance_writer, "ProvenanceInputs")
    cls = provenance_writer.ProvenanceInputs
    assert isinstance(cls, type)
    assert dataclasses.is_dataclass(cls)

    field_names = {f.name for f in dataclasses.fields(cls)}
    for name in DOCUMENTED_FIELDS:
        assert name in field_names, name

    inputs = cls(**_documented_kwargs())
    assert dataclasses.is_dataclass(inputs)
    assert isinstance(inputs, cls)
    assert inputs.component_id == "comp-foo"
    assert inputs.attempts == 1
    assert inputs.provenance_hit is False


def test_write_provenance_accepts_a_provenance_inputs_instance(tmp_path):
    repo_root = Path(tmp_path)
    inputs = provenance_writer.ProvenanceInputs(**_documented_kwargs())

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert ver_manifest.is_file()

    gen_bytes = gen_manifest.read_bytes()
    assert gen_bytes == ver_manifest.read_bytes()

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["attempts"] == 1
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"] is None
    assert manifest["verification_run_id"] == "foo-attempt-1"