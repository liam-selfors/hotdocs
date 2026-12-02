# hotdocs-criterion: sha256:539acee5511668a59aaa3ebf800bbd05351f2ffa575d60fbb56c87763559dc65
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


def _field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
        attempt_history=[],
        gate_versions={},
        spec_bundle_parts=None,
    )


def test_provenance_inputs_is_real_dataclass_with_documented_fields():
    assert hasattr(provenance_writer, "ProvenanceInputs")
    cls = provenance_writer.ProvenanceInputs
    assert isinstance(cls, type)
    assert dataclasses.is_dataclass(cls)

    inputs = _build_inputs()
    assert dataclasses.is_dataclass(inputs)
    assert isinstance(inputs, cls)

    field_names = {f.name for f in dataclasses.fields(cls)}
    for name in DOCUMENTED_FIELDS:
        assert name in field_names, name

    assert _field(inputs, "component_id") == "comp-foo"
    assert _field(inputs, "attempts") == 1
    assert _field(inputs, "provenance_hit") is False


def test_write_provenance_accepts_provenance_inputs_dataclass(tmp_path):
    repo_root = Path(tmp_path)
    inputs = _build_inputs()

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
    assert manifest["verification_run_id"] == "foo-attempt-1"