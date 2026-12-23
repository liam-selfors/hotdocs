# hotdocs-criterion: sha256:580bb098601d0634741c4f94e228caa78b1a15e4fc243fbde7f102f132007aa3
import json
import re
import types
from pathlib import Path

import provenance_writer


EXPECTED_KEYS = [
    "kind",
    "version",
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "characterization",
    "written_at",
]

SOURCE_HASH = "sha256:" + "a" * 64
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"
OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
COMPONENT_ID = "comp-foo"
WRITTEN_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _report(results, overall):
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {
                "id": "AC-FOO-00" + str(i + 1),
                "covers": "R-FOO-00" + str(i + 1),
                "kind": "compiled",
                "result": r,
            }
            for i, r in enumerate(results)
        ],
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
        "overall": overall,
    }


def _dataclass_inputs(report):
    return provenance_writer.SealedProvenanceInputs(
        component_id=COMPONENT_ID,
        owners=list(OWNERS),
        source_path=SOURCE_PATH,
        source_hash=SOURCE_HASH,
        verifier_version=VERIFIER_VERSION,
        verification_report=report,
    )


def _manifest_path(repo_root):
    return Path(repo_root) / "pipeline" / "foo" / ".sealed-provenance.json"


def _read_manifest(repo_root):
    path = _manifest_path(repo_root)
    assert path.is_file(), "expected manifest at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def _all_files(repo_root):
    return sorted(
        p.relative_to(repo_root).as_posix()
        for p in Path(repo_root).rglob("*")
        if p.is_file()
    )


def _assert_nothing_under_gen_or_verification(repo_root):
    for name in ("gen", "verification"):
        d = Path(repo_root) / name
        if d.exists():
            files = [p for p in d.rglob("*") if p.is_file()]
            assert files == [], "unexpected files under " + name + "/: " + repr(files)


def test_all_pass_manifest_written_with_exact_keys_and_values(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _report(["pass", "pass", "pass"], "pass")
    inputs = _dataclass_inputs(report)

    provenance_writer.write_sealed_provenance(COMPONENT_ID, inputs, repo_root)

    data = _read_manifest(repo_root)
    assert isinstance(data, dict)
    assert list(data.keys()) == EXPECTED_KEYS

    assert data["kind"] == "sealed-provenance"
    assert data["version"] == 1
    assert type(data["version"]) is int
    assert data["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    assert data["component_id"] == COMPONENT_ID
    assert data["owners"] == OWNERS
    assert data["source_path"] == SOURCE_PATH
    assert data["source_hash"] == SOURCE_HASH
    assert data["verifier_version"] == VERIFIER_VERSION
    assert isinstance(data["written_at"], str)
    assert WRITTEN_AT_RE.match(data["written_at"]), data["written_at"]

    _assert_nothing_under_gen_or_verification(repo_root)
    assert _all_files(repo_root) == ["pipeline/foo/.sealed-provenance.json"]


def test_one_failed_criterion_gives_fail_characterization(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _report(["pass", "fail", "pass"], "fail")
    inputs = _dataclass_inputs(report)

    provenance_writer.write_sealed_provenance(COMPONENT_ID, inputs, repo_root)

    data = _read_manifest(repo_root)
    assert list(data.keys()) == EXPECTED_KEYS
    assert data["characterization"] == {
        "overall": "fail",
        "criteria_passed": 2,
        "criteria_total": 3,
    }
    _assert_nothing_under_gen_or_verification(repo_root)


def test_plain_dict_inputs_and_attribute_criteria_give_same_manifest(tmp_path):
    repo_a = tmp_path / "a"
    repo_a.mkdir()
    repo_b = tmp_path / "b"
    repo_b.mkdir()

    dict_report = _report(["pass", "pass", "pass"], "pass")
    provenance_writer.write_sealed_provenance(
        COMPONENT_ID, _dataclass_inputs(dict_report), repo_a
    )
    expected = _read_manifest(repo_a)

    attr_report = _report(["pass", "pass", "pass"], "pass")
    attr_report["criteria"] = [
        types.SimpleNamespace(**entry) for entry in attr_report["criteria"]
    ]
    plain_inputs = {
        "component_id": COMPONENT_ID,
        "owners": list(OWNERS),
        "source_path": SOURCE_PATH,
        "source_hash": SOURCE_HASH,
        "verifier_version": VERIFIER_VERSION,
        "verification_report": attr_report,
    }
    provenance_writer.write_sealed_provenance(COMPONENT_ID, plain_inputs, repo_b)
    actual = _read_manifest(repo_b)

    assert list(actual.keys()) == EXPECTED_KEYS
    assert WRITTEN_AT_RE.match(actual["written_at"]), actual["written_at"]
    expected_wo_time = {k: v for k, v in expected.items() if k != "written_at"}
    actual_wo_time = {k: v for k, v in actual.items() if k != "written_at"}
    assert actual_wo_time == expected_wo_time
    assert actual["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    _assert_nothing_under_gen_or_verification(repo_b)
    assert _all_files(repo_b) == ["pipeline/foo/.sealed-provenance.json"]