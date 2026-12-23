# hotdocs-criterion: sha256:f94b17d26cd4b0dc2a23ab9352bd08a905cf752eecbe3600a67b94fc1c5b7397
import json
import os
from pathlib import Path

import pytest

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch="a", n=64):
    return "sha256:" + ch * n


def valid_report():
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


def valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": _hash("a"),
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": valid_report(),
    }


EXISTING_MANIFEST = b'{"existing": "manifest, never to be touched"}\n'


def snapshot(root):
    result = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        result[str(d.relative_to(root))] = None
        for name in filenames:
            p = d / name
            result[str(p.relative_to(root))] = p.read_bytes()
    return result


def make_repo(tmp_path):
    repo = tmp_path / "work" / "repo"
    src = repo / "pipeline" / "foo"
    src.mkdir(parents=True)
    (src / ".sealed-provenance.json").write_bytes(EXISTING_MANIFEST)
    return repo


def assert_rejected(tmp_path, component_id, inputs):
    repo = make_repo(tmp_path)
    before = snapshot(tmp_path)
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo)
    after = snapshot(tmp_path)
    assert after == before
    assert (repo / "pipeline" / "foo" / ".sealed-provenance.json").read_bytes() == EXISTING_MANIFEST


# --- inputs not a mapping/object, or missing a field -----------------------

@pytest.mark.parametrize("inputs", [None, [], ["comp-foo"], "comp-foo"],
                         ids=["none", "empty-list", "list", "string"])
def test_inputs_not_a_mapping(tmp_path, inputs):
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize("missing", [
    "component_id", "owners", "source_path", "source_hash",
    "verifier_version", "verification_report",
])
def test_inputs_missing_field(tmp_path, missing):
    inputs = valid_inputs()
    del inputs[missing]
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- one field changed to an invalid value ---------------------------------

@pytest.mark.parametrize("value", [5, "Comp-foo", "foo"],
                         ids=["int", "uppercase", "no-prefix"])
def test_bad_component_id(tmp_path, value):
    inputs = valid_inputs()
    inputs["component_id"] = value
    assert_rejected(tmp_path, value, inputs)


@pytest.mark.parametrize("value", [
    "pipeline-team", [], [5], ["pipeline-team", ""], ["Pipeline"],
], ids=["string", "empty", "int-entry", "empty-entry", "uppercase-entry"])
def test_bad_owners(tmp_path, value):
    inputs = valid_inputs()
    inputs["owners"] = value
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize("value", [5, "a b/", "../x/", "gen/foo/", "/abs/"],
                         ids=["int", "space", "parent", "gen", "absolute"])
def test_bad_source_path(tmp_path, value):
    inputs = valid_inputs()
    inputs["source_path"] = value
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize("value", [
    5,
    "sha256:" + "a" * 63,
    "sha256:" + "A" * 64,
    "sha1:" + "a" * 64,
], ids=["int", "63-digits", "uppercase", "sha1"])
def test_bad_source_hash(tmp_path, value):
    inputs = valid_inputs()
    inputs["source_hash"] = value
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize("value", [5, "verifier-orchestrator@2", "other@2.0.0"],
                         ids=["int", "short-version", "other-name"])
def test_bad_verifier_version(tmp_path, value):
    inputs = valid_inputs()
    inputs["verifier_version"] = value
    assert_rejected(tmp_path, "comp-foo", inputs)


def _report_with(**changes):
    r = valid_report()
    r.update(changes)
    return r


def _bad_reports():
    no_result = valid_report()
    no_result["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled"},
    ]
    pass_with_skipped = valid_report()
    pass_with_skipped["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped"},
    ]
    pass_with_skipped["overall"] = "pass"
    return [
        ("none", None),
        ("list", []),
        ("overall-ok", _report_with(overall="ok")),
        ("overall-int", _report_with(overall=5)),
        ("criteria-not-list", _report_with(criteria="AC-FOO-001")),
        ("criteria-dict", _report_with(criteria={"AC-FOO-001": "pass"})),
        ("entry-no-result", no_result),
        ("pass-with-skipped", pass_with_skipped),
    ]


@pytest.mark.parametrize("report", [r for _, r in _bad_reports()],
                         ids=[i for i, _ in _bad_reports()])
def test_bad_verification_report(tmp_path, report):
    inputs = valid_inputs()
    inputs["verification_report"] = report
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- valid "fail" reports are written --------------------------------------

def _write_and_read(tmp_path, inputs, source_dir="pipeline/foo"):
    repo = tmp_path / "repo"
    (repo / source_dir).mkdir(parents=True)
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo)
    path = repo / source_dir / ".sealed-provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fail_report_is_written(tmp_path):
    inputs = valid_inputs()
    inputs["verification_report"] = _report_with(
        overall="fail",
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "fail"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
        ],
    )
    manifest = _write_and_read(tmp_path, inputs)
    ch = manifest["characterization"]
    assert ch["overall"] == "fail"
    assert ch["criteria_passed"] == 0
    assert ch["criteria_total"] == 2
    assert type(ch["criteria_passed"]) is int


def test_fail_report_with_skipped_is_written(tmp_path):
    inputs = valid_inputs()
    inputs["verification_report"] = _report_with(
        overall="fail",
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped"},
            {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "compiled", "result": "fail"},
            {"id": "AC-FOO-004", "covers": "R-FOO-004", "kind": "llm-judge", "result": "skipped"},
        ],
    )
    manifest = _write_and_read(tmp_path, inputs)
    ch = manifest["characterization"]
    assert ch["overall"] == "fail"
    assert ch["criteria_passed"] == 1
    assert ch["criteria_total"] == 4


# --- source_path without trailing slash ------------------------------------

def test_source_path_without_trailing_slash(tmp_path):
    inputs = valid_inputs()
    inputs["source_path"] = "pipeline/foo"
    manifest = _write_and_read(tmp_path, inputs)
    assert manifest["source_path"] == "pipeline/foo"
    assert manifest["component_id"] == "comp-foo"
    assert manifest["kind"] == "sealed-provenance"