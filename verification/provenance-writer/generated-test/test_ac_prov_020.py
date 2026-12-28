# hotdocs-criterion: sha256:c0dcd618b12c08130ef5247e1a049b16ddaf6dbad5ccde5ad610aa86172dbac1
import copy
import json
from pathlib import Path

import pytest

import provenance_writer


def _valid_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "overall": "pass",
    }


def _valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "legacy/foo/",
        "source_hash": "sha256:" + "a" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _valid_report(),
    }


def _files_under(root):
    return sorted(str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file())


def _assert_rejected(tmp_path, component_id, inputs):
    repo_root = tmp_path / "work" / "repo"
    repo_root.mkdir(parents=True)
    before = _files_under(tmp_path)
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo_root)
    assert _files_under(tmp_path) == before


@pytest.mark.parametrize("inputs", [None, [], ["comp-foo"], "comp-foo"])
def test_inputs_not_mapping_or_object(tmp_path, inputs):
    _assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "missing",
    ["component_id", "owners", "source_path", "source_hash", "verifier_version", "verification_report"],
)
def test_missing_field(tmp_path, missing):
    inputs = _valid_inputs()
    del inputs[missing]
    _assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize("value", [5, "Comp-foo", "foo"])
def test_bad_component_id(tmp_path, value):
    inputs = _valid_inputs()
    inputs["component_id"] = value
    _assert_rejected(tmp_path, value, inputs)


def test_component_id_argument_differs(tmp_path):
    _assert_rejected(tmp_path, "comp-bar", _valid_inputs())


BAD_FIELDS = [
    ("owners", "pipeline-team"),
    ("owners", []),
    ("owners", [5]),
    ("owners", ["pipeline-team", ""]),
    ("owners", ["Pipeline"]),
    ("source_path", 5),
    ("source_path", "a b/"),
    ("source_path", "../x/"),
    ("source_path", "gen/foo/"),
    ("source_path", "/abs/"),
    ("source_hash", 5),
    ("source_hash", "sha256:" + "a" * 63),
    ("source_hash", "sha256:" + "A" * 64),
    ("source_hash", "sha1:" + "a" * 64),
    ("verifier_version", 5),
    ("verifier_version", "verifier-orchestrator@2"),
    ("verifier_version", "other@2.0.0"),
]


@pytest.mark.parametrize("name,value", BAD_FIELDS)
def test_bad_field_value(tmp_path, name, value):
    inputs = _valid_inputs()
    inputs[name] = copy.deepcopy(value)
    _assert_rejected(tmp_path, "comp-foo", inputs)


def _bad_reports():
    ok_overall = _valid_report()
    ok_overall["overall"] = "ok"
    int_overall = _valid_report()
    int_overall["overall"] = 5
    criteria_not_list = _valid_report()
    criteria_not_list["criteria"] = "not-a-list"
    no_result = _valid_report()
    del no_result["criteria"][1]["result"]
    pass_with_skipped = _valid_report()
    pass_with_skipped["criteria"][1]["result"] = "skipped"
    return [
        ("none", None),
        ("list", []),
        ("overall-ok", ok_overall),
        ("overall-int", int_overall),
        ("criteria-not-list", criteria_not_list),
        ("entry-no-result", no_result),
        ("pass-with-skipped", pass_with_skipped),
    ]


@pytest.mark.parametrize("label,report", _bad_reports(), ids=[r[0] for r in _bad_reports()])
def test_bad_verification_report(tmp_path, label, report):
    inputs = _valid_inputs()
    inputs["verification_report"] = report
    _assert_rejected(tmp_path, "comp-foo", inputs)


def test_invalid_input_leaves_existing_manifest_untouched(tmp_path):
    repo_root = tmp_path / "repo"
    target = repo_root / "legacy" / "foo" / ".sealed-provenance.json"
    target.parent.mkdir(parents=True)
    original = b'{"existing": true}\n'
    target.write_bytes(original)
    inputs = _valid_inputs()
    inputs["source_hash"] = "sha1:" + "a" * 64
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    assert target.read_bytes() == original
    assert _files_under(repo_root) == ["legacy/foo/.sealed-provenance.json"]


def _read_manifest(repo_root, source_path):
    path = Path(repo_root) / source_path / ".sealed-provenance.json"
    assert path.is_file(), path
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fail_report_is_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _valid_inputs()
    report = _valid_report()
    report["overall"] = "fail"
    for entry in report["criteria"]:
        entry["result"] = "fail"
    inputs["verification_report"] = report
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    manifest = _read_manifest(repo_root, "legacy/foo/")
    assert manifest["characterization"] == {
        "overall": "fail",
        "criteria_passed": 0,
        "criteria_total": 2,
    }


def test_skipped_entries_report_is_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _valid_inputs()
    report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped"},
            {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "llm-judge", "result": "skipped"},
        ],
        "overall": "fail",
    }
    inputs["verification_report"] = report
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    manifest = _read_manifest(repo_root, "legacy/foo/")
    assert manifest["characterization"] == {
        "overall": "fail",
        "criteria_passed": 1,
        "criteria_total": 3,
    }


def test_source_path_without_trailing_slash_written_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _valid_inputs()
    inputs["source_path"] = "pipeline/foo"
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    target = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert target.is_file()
    manifest = json.loads(target.read_text(encoding="utf-8"))
    assert manifest["source_path"] == "pipeline/foo"
    assert manifest["component_id"] == "comp-foo"
    assert manifest["characterization"] == {
        "overall": "pass",
        "criteria_passed": 2,
        "criteria_total": 2,
    }