# hotdocs-criterion: sha256:9d8a406e2272039e6b3efd2e8c0cd8de1d591fdf4608798485449c21e5b8712a
import json
import re
from datetime import datetime, timezone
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

WRITTEN_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")

OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
SOURCE_HASH = "sha256:" + "a" * 64
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"


class _Entry:
    def __init__(self, cid, result):
        self.id = cid
        self.covers = "R-FOO-00" + cid[-1]
        self.kind = "compiled"
        self.result = result


def _report(results, overall):
    return {
        "component_id": "comp-foo",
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
        component_id="comp-foo",
        owners=list(OWNERS),
        source_path=SOURCE_PATH,
        source_hash=SOURCE_HASH,
        verifier_version=VERIFIER_VERSION,
        verification_report=report,
    )


def _all_files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _write_and_read(repo_root, inputs):
    before = _now()
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    after = _now()
    path = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert list(data.keys()) == EXPECTED_KEYS
    assert WRITTEN_AT_RE.match(data["written_at"])
    written = datetime.strptime(data["written_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc
    )
    assert before <= written <= after
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()
    assert _all_files(repo_root) == ["pipeline/foo/.sealed-provenance.json"]
    return data


def _assert_copied(data):
    assert data["kind"] == "sealed-provenance"
    assert data["version"] == 1
    assert type(data["version"]) is int
    assert data["component_id"] == "comp-foo"
    assert data["owners"] == OWNERS
    assert data["source_path"] == SOURCE_PATH
    assert data["source_hash"] == SOURCE_HASH
    assert data["verifier_version"] == VERIFIER_VERSION


def test_all_pass_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    data = _write_and_read(repo_root, _dataclass_inputs(_report(["pass", "pass", "pass"], "pass")))
    _assert_copied(data)
    assert data["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    assert list(data["characterization"].keys()) == ["overall", "criteria_passed", "criteria_total"]


def test_one_failing_criterion(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    data = _write_and_read(repo_root, _dataclass_inputs(_report(["pass", "fail", "pass"], "fail")))
    _assert_copied(data)
    assert data["characterization"] == {
        "overall": "fail",
        "criteria_passed": 2,
        "criteria_total": 3,
    }


def test_plain_dict_inputs_and_attribute_entries(tmp_path):
    root_a = tmp_path / "a"
    root_a.mkdir()
    expected = _write_and_read(root_a, _dataclass_inputs(_report(["pass", "pass", "pass"], "pass")))

    report = _report(["pass", "pass", "pass"], "pass")
    report["criteria"] = [_Entry("AC-FOO-00" + str(i + 1), "pass") for i in range(3)]
    inputs = {
        "component_id": "comp-foo",
        "owners": list(OWNERS),
        "source_path": SOURCE_PATH,
        "source_hash": SOURCE_HASH,
        "verifier_version": VERIFIER_VERSION,
        "verification_report": report,
    }
    root_b = tmp_path / "b"
    root_b.mkdir()
    data = _write_and_read(root_b, inputs)
    _assert_copied(data)
    assert data["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    expected_cmp = dict(expected)
    data_cmp = dict(data)
    del expected_cmp["written_at"]
    del data_cmp["written_at"]
    assert data_cmp == expected_cmp