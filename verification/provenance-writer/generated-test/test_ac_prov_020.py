# hotdocs-criterion: sha256:87c8deca8f4dbca9143652115f5fa38aac282a231b4ee809ced4c8bd6fe58851
import copy
import json
from pathlib import Path

import pytest

import provenance_writer


EXISTING_MANIFEST = b'{"kind": "pre-existing", "untouched": true}\n'

HASH = "sha256:" + "0123456789abcdef" * 4


def valid_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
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
        "source_hash": HASH,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": valid_report(),
    }


def snapshot(root):
    root = Path(root)
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def prepare_repo(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "pipeline" / "foo").mkdir(parents=True)
    (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").write_bytes(EXISTING_MANIFEST)
    return repo_root


def assert_rejected(tmp_path, component_id, inputs):
    repo_root = prepare_repo(tmp_path)
    before = snapshot(repo_root)
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo_root)
    after = snapshot(repo_root)
    assert after == before
    assert (repo_root / "pipeline" / "foo" / ".sealed-provenance.json").read_bytes() == EXISTING_MANIFEST


# --- Inputs that are not a mapping or object at all ---------------------------

@pytest.mark.parametrize("inputs", [None, [], ["comp-foo"], "comp-foo"], ids=["none", "empty-list", "list", "string"])
def test_non_mapping_inputs_rejected(tmp_path, inputs):
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- Each required field missing in turn ---------------------------------------

@pytest.mark.parametrize(
    "missing",
    ["component_id", "owners", "source_path", "source_hash", "verifier_version", "verification_report"],
)
def test_missing_field_rejected(tmp_path, missing):
    inputs = valid_inputs()
    del inputs[missing]
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- One field changed to a bad value ------------------------------------------

@pytest.mark.parametrize("bad", [5, "Comp-foo", "foo"], ids=["int", "uppercase", "no-prefix"])
def test_bad_component_id_rejected(tmp_path, bad):
    inputs = valid_inputs()
    inputs["component_id"] = bad
    assert_rejected(tmp_path, bad, inputs)


def test_component_id_argument_differing_from_inputs_rejected(tmp_path):
    inputs = valid_inputs()
    assert_rejected(tmp_path, "comp-bar", inputs)


@pytest.mark.parametrize(
    "bad",
    ["pipeline-team", [], [5], ["pipeline-team", ""], ["Pipeline"]],
    ids=["string", "empty", "int-entry", "empty-entry", "uppercase-entry"],
)
def test_bad_owners_rejected(tmp_path, bad):
    inputs = valid_inputs()
    inputs["owners"] = bad
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "bad",
    [5, "a b/", "../x/", "gen/foo/", "/abs/"],
    ids=["int", "space", "dotdot", "gen", "absolute"],
)
def test_bad_source_path_rejected(tmp_path, bad):
    inputs = valid_inputs()
    inputs["source_path"] = bad
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "bad",
    [
        5,
        "sha256:" + "a" * 63,
        "sha256:" + "A" * 64,
        "sha1:" + "a" * 64,
    ],
    ids=["int", "63-hex", "uppercase-hex", "sha1-prefix"],
)
def test_bad_source_hash_rejected(tmp_path, bad):
    inputs = valid_inputs()
    inputs["source_hash"] = bad
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "bad",
    [5, "verifier-orchestrator@2", "other@2.0.0"],
    ids=["int", "short-version", "other-name"],
)
def test_bad_verifier_version_rejected(tmp_path, bad):
    inputs = valid_inputs()
    inputs["verifier_version"] = bad
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- Bad verification reports --------------------------------------------------

def _report_overall_ok():
    r = valid_report()
    r["overall"] = "ok"
    return r


def _report_overall_int():
    r = valid_report()
    r["overall"] = 5
    return r


def _report_criteria_not_list():
    r = valid_report()
    r["criteria"] = {"AC-FOO-001": "pass"}
    return r


def _report_entry_without_result():
    r = valid_report()
    del r["criteria"][1]["result"]
    return r


def _report_pass_with_skipped():
    r = valid_report()
    r["criteria"][1]["result"] = "skipped"
    r["overall"] = "pass"
    return r


@pytest.mark.parametrize(
    "report_factory",
    [
        lambda: None,
        lambda: [valid_report()],
        _report_overall_ok,
        _report_overall_int,
        _report_criteria_not_list,
        _report_entry_without_result,
        _report_pass_with_skipped,
    ],
    ids=["none", "list", "overall-ok", "overall-int", "criteria-not-list", "entry-no-result", "pass-with-skipped"],
)
def test_bad_report_rejected(tmp_path, report_factory):
    inputs = valid_inputs()
    inputs["verification_report"] = report_factory()
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- Valid "fail" reports are written ------------------------------------------

def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def read_manifest(repo_root, rel_dir):
    path = Path(repo_root) / rel_dir / ".sealed-provenance.json"
    assert path.is_file()
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fail_report_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    report = inputs["verification_report"]
    for c in report["criteria"]:
        c["result"] = "fail"
    report["overall"] = "fail"
    provenance_writer.write_sealed_provenance("comp-foo", copy.deepcopy(inputs), repo_root)
    manifest = read_manifest(repo_root, "pipeline/foo")
    ch = field(manifest, "characterization")
    assert ch == {"overall": "fail", "criteria_passed": 0, "criteria_total": 2}
    assert manifest["component_id"] == "comp-foo"
    assert manifest["source_path"] == "pipeline/foo/"


def test_report_with_skipped_entries_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    report = inputs["verification_report"]
    report["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped", "rationale": None},
        {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "llm-judge", "result": "skipped", "rationale": None},
        {"id": "AC-FOO-004", "covers": "R-FOO-004", "kind": "compiled", "result": "fail"},
    ]
    report["overall"] = "fail"
    provenance_writer.write_sealed_provenance("comp-foo", copy.deepcopy(inputs), repo_root)
    manifest = read_manifest(repo_root, "pipeline/foo")
    assert manifest["characterization"] == {"overall": "fail", "criteria_passed": 1, "criteria_total": 4}


# --- source_path without trailing slash ---------------------------------------

def test_source_path_without_trailing_slash_written_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    inputs["source_path"] = "pipeline/foo"
    provenance_writer.write_sealed_provenance("comp-foo", copy.deepcopy(inputs), repo_root)
    manifest = read_manifest(repo_root, "pipeline/foo")
    assert manifest["source_path"] == "pipeline/foo"
    assert manifest["kind"] == "sealed-provenance"
    assert manifest["component_id"] == "comp-foo"
    assert manifest["characterization"] == {"overall": "pass", "criteria_passed": 2, "criteria_total": 2}