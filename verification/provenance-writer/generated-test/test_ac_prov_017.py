# hotdocs-criterion: sha256:ed3c8fb949ec8849b760e148bcd792b14ad6f014732526084c9837caa8e999ff
import dataclasses
import json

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


def _build_inputs():
    cls = provenance_writer.ProvenanceInputs
    return cls(
        component_id="comp-foo",
        generation_result={"files": {}},
        verification_report=None,
        license_scan_result={},
        secret_scan_result={},
        provenance_hit=False,
        attempts=1,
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
        gate_versions={"compiler": "1.0.0"},
        spec_bundle_parts={
            "spec": "sha256:" + "a" * 64,
            "dependency_code": "sha256:" + "b" * 64,
        },
    )


def test_provenance_inputs_is_a_real_dataclass_constructible_by_keyword():
    assert hasattr(provenance_writer, "ProvenanceInputs")
    cls = provenance_writer.ProvenanceInputs
    assert isinstance(cls, type)
    assert dataclasses.is_dataclass(cls)

    field_names = {f.name for f in dataclasses.fields(cls)}
    for name in DOCUMENTED_FIELDS:
        assert name in field_names, name

    inputs = _build_inputs()
    assert isinstance(inputs, cls)
    assert dataclasses.is_dataclass(inputs)
    assert inputs.component_id == "comp-foo"
    assert inputs.attempts == 1


def test_write_provenance_accepts_provenance_inputs_instance(tmp_path):
    inputs = _build_inputs()

    result = provenance_writer.write_provenance("comp-foo", inputs, tmp_path)
    assert result is None

    gen_manifest = tmp_path / "gen" / "foo" / ".provenance.json"
    ver_manifest = tmp_path / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert ver_manifest.is_file()

    gen_bytes = gen_manifest.read_bytes()
    assert gen_bytes == ver_manifest.read_bytes()

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["attempts"] == 1
    assert manifest["provenance_hit"] is False
    assert manifest["verification_run_id"] == "foo-attempt-1"