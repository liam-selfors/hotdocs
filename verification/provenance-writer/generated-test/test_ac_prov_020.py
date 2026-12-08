# hotdocs-criterion: sha256:eca08fcdbd010bc8e99e030c528a9b0d1a5d01da4f8f552ade4780b232e2dedc
"""AC-PROV-020: write_sealed_provenance validates before writing, never invents.

Covers: R-PROV-019
"""

import json
from pathlib import Path

import pytest

import provenance_writer


HEX64 = "0123456789abcdef" * 4
MANIFEST_NAME = ".sealed-provenance.json"
SENTINEL = b'{"sentinel": "existing manifest, must stay untouched"}\n'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def valid_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + HEX64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": valid_report(),
    }


def snapshot(root):
    """Every directory and file under root, with file bytes."""
    result = {}
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            result[rel] = None
        else:
            result[rel] = p.read_bytes()
    return result


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    existing = repo_root / "pipeline" / "foo"
    existing.mkdir(parents=True)
    (existing / MANIFEST_NAME).write_bytes(SENTINEL)
    return repo_root


def assert_rejected(tmp_path, component_id, inputs):
    repo_root = make_repo(tmp_path)
    before = snapshot(tmp_path)
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, repo_root)
    after = snapshot(tmp_path)
    assert after == before, "a rejected call wrote something"
    assert (repo_root / "pipeline" / "foo" / MANIFEST_NAME).read_bytes() == SENTINEL


# --- Not a mapping or object at all -------------------------------------------

@pytest.mark.parametrize("bad", [None, [], ["comp-foo"], "comp-foo"], ids=["none", "empty-list", "list", "string"])
def test_inputs_not_a_mapping_rejected(tmp_path, bad):
    assert_rejected(tmp_path, "comp-foo", bad)


# --- Each required field missing in turn --------------------------------------

@pytest.mark.parametrize(
    "missing",
    ["component_id", "owners", "source_path", "source_hash", "verifier_version", "verification_report"],
)
def test_missing_field_rejected(tmp_path, missing):
    inputs = valid_inputs()
    del inputs[missing]
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- One field changed to an invalid value ------------------------------------

BAD_VALUES = [
    ("component_id", 5),
    ("component_id", "Comp-foo"),
    ("component_id", "foo"),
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
    ("source_hash", "sha256:" + HEX64[:63]),
    ("source_hash", "sha256:" + HEX64.upper()),
    ("source_hash", "sha1:" + HEX64),
    ("verifier_version", 5),
    ("verifier_version", "verifier-orchestrator@2"),
    ("verifier_version", "other@2.0.0"),
]


@pytest.mark.parametrize("name,value", BAD_VALUES, ids=[n + "=" + repr(v) for n, v in BAD_VALUES])
def test_invalid_field_value_rejected(tmp_path, name, value):
    inputs = valid_inputs()
    inputs[name] = value
    # For component_id the argument matches the changed value.
    component_id = value if name == "component_id" else "comp-foo"
    assert_rejected(tmp_path, component_id, inputs)


# --- Invalid verification reports --------------------------------------------

def _report_overall_ok():
    r = valid_report()
    r["overall"] = "ok"
    return r


def _report_overall_5():
    r = valid_report()
    r["overall"] = 5
    return r


def _report_criteria_not_list():
    r = valid_report()
    r["criteria"] = "AC-FOO-001"
    return r


def _report_entry_no_result():
    r = valid_report()
    r["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled"},
    ]
    return r


def _report_pass_with_skipped():
    r = valid_report()
    r["overall"] = "pass"
    r["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped", "rationale": None},
    ]
    return r


BAD_REPORTS = [
    ("none", lambda: None),
    ("list", lambda: [valid_report()]),
    ("overall-ok", _report_overall_ok),
    ("overall-5", _report_overall_5),
    ("criteria-not-list", _report_criteria_not_list),
    ("entry-without-result", _report_entry_no_result),
    ("pass-with-skipped", _report_pass_with_skipped),
]


@pytest.mark.parametrize("make", [m for _, m in BAD_REPORTS], ids=[i for i, _ in BAD_REPORTS])
def test_invalid_report_rejected(tmp_path, make):
    inputs = valid_inputs()
    inputs["verification_report"] = make()
    assert_rejected(tmp_path, "comp-foo", inputs)


# --- Failing reports are written, counting only "pass" entries ---------------

def _read_manifest(path):
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fail_report_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    report = valid_report()
    report["overall"] = "fail"
    report["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "fail"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail"},
        {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "compiled", "result": "fail"},
    ]
    inputs["verification_report"] = report
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    manifest = _read_manifest(repo_root / "pipeline" / "foo" / MANIFEST_NAME)
    ch = manifest["characterization"]
    assert ch["overall"] == "fail"
    assert ch["criteria_passed"] == 0
    assert ch["criteria_total"] == 3


def test_skipped_entries_report_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    report = valid_report()
    report["overall"] = "fail"
    report["criteria"] = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped", "rationale": None},
        {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "llm-judge", "result": "skipped", "rationale": None},
        {"id": "AC-FOO-004", "covers": "R-FOO-004", "kind": "compiled", "result": "pass"},
    ]
    inputs["verification_report"] = report
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    manifest = _read_manifest(repo_root / "pipeline" / "foo" / MANIFEST_NAME)
    ch = manifest["characterization"]
    assert ch["overall"] == "fail"
    assert ch["criteria_passed"] == 2
    assert ch["criteria_total"] == 4


# --- source_path without a trailing slash -------------------------------------

def test_source_path_without_trailing_slash_written_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = valid_inputs()
    inputs["source_path"] = "pipeline/foo"
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    manifest = _read_manifest(repo_root / "pipeline" / "foo" / MANIFEST_NAME)
    assert manifest["source_path"] == "pipeline/foo"
    assert manifest["component_id"] == "comp-foo"
    assert manifest["owners"] == ["pipeline-team"]
    assert manifest["source_hash"] == "sha256:" + HEX64
    assert manifest["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert manifest["characterization"] == {
        "overall": "pass",
        "criteria_passed": 2,
        "criteria_total": 2,
    }