# hotdocs-criterion: sha256:e6dbd8fbd3728ad1e5613bada913ccd15d7ba8fc9cd4ece0fc10fda4174a8427
"""AC-PROV-018: write_sealed_provenance writes exactly one valid sealed
provenance manifest at <repo_root>/<source_path>/.sealed-provenance.json."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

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

OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
SOURCE_HASH = "sha256:" + "0123456789abcdef" * 4
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"
WRITTEN_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _criteria_dicts(results):
    return [
        {
            "id": "AC-FOO-00" + str(i + 1),
            "covers": "R-FOO-00" + str(i + 1),
            "kind": "compiled",
            "result": result,
        }
        for i, result in enumerate(results)
    ]


def _report_dict(overall, results):
    return {
        "component_id": "comp-foo",
        "criteria": _criteria_dicts(results),
        "requirement_results": {},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _report_object(overall, results):
    criteria = [SimpleNamespace(**c) for c in _criteria_dicts(results)]
    return SimpleNamespace(
        component_id="comp-foo",
        criteria=criteria,
        requirement_results={},
        interface_drift=False,
        mutation_score=None,
        mutation_error=None,
        assets=[],
        drivers=[],
        overall=overall,
    )


def _input_fields(report):
    return {
        "component_id": "comp-foo",
        "owners": list(OWNERS),
        "source_path": SOURCE_PATH,
        "source_hash": SOURCE_HASH,
        "verifier_version": VERIFIER_VERSION,
        "verification_report": report,
    }


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _run(repo_root, inputs):
    before = _now()
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    after = _now()
    path = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert path.is_file(), "manifest not written at " + str(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert list(data.keys()) == EXPECTED_KEYS

    written_at = data["written_at"]
    assert isinstance(written_at, str) and WRITTEN_AT_RE.match(written_at), written_at
    ts = datetime.strptime(written_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert before <= ts <= after

    # Nothing written under gen/ or verification/, and no other file at all.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()
    files = sorted(p.relative_to(repo_root).as_posix() for p in repo_root.rglob("*") if p.is_file())
    assert files == ["pipeline/foo/.sealed-provenance.json"]
    return data


def _assert_copied_inputs(data):
    assert data["kind"] == "sealed-provenance"
    assert data["version"] == 1 and type(data["version"]) is int
    assert data["component_id"] == "comp-foo"
    assert data["owners"] == OWNERS
    assert data["source_path"] == SOURCE_PATH
    assert data["source_hash"] == SOURCE_HASH
    assert data["verifier_version"] == VERIFIER_VERSION


def test_all_pass_writes_exact_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = provenance_writer.SealedProvenanceInputs(
        **_input_fields(_report_dict("pass", ["pass", "pass", "pass"]))
    )
    data = _run(repo_root, inputs)
    _assert_copied_inputs(data)
    assert data["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    assert list(data["characterization"].keys()) == ["overall", "criteria_passed", "criteria_total"]


def test_one_failed_criterion_characterized_as_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = provenance_writer.SealedProvenanceInputs(
        **_input_fields(_report_dict("fail", ["pass", "fail", "pass"]))
    )
    data = _run(repo_root, inputs)
    _assert_copied_inputs(data)
    assert data["characterization"] == {
        "overall": "fail",
        "criteria_passed": 2,
        "criteria_total": 3,
    }


def test_plain_dict_inputs_and_attribute_criteria_write_same_manifest(tmp_path):
    root_a = tmp_path / "a"
    root_a.mkdir()
    root_b = tmp_path / "b"
    root_b.mkdir()

    dataclass_inputs = provenance_writer.SealedProvenanceInputs(
        **_input_fields(_report_dict("pass", ["pass", "pass", "pass"]))
    )
    data_a = _run(root_a, dataclass_inputs)

    dict_inputs = _input_fields(_report_object("pass", ["pass", "pass", "pass"]))
    data_b = _run(root_b, dict_inputs)

    _assert_copied_inputs(data_b)
    assert data_b["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    strip = lambda d: {k: v for k, v in d.items() if k != "written_at"}
    assert strip(data_b) == strip(data_a)
    assert list(data_b.keys()) == list(data_a.keys())