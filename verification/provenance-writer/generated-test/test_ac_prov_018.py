# hotdocs-criterion: sha256:59bfefdaee0604551fcd255a958ec749ad886d8c316ba7ce0d0cd842f8d19235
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

SOURCE_HASH = "sha256:" + "a" * 64
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"
OWNERS = ["pipeline-team", "alice"]
SOURCE_PATH = "pipeline/foo/"
WRITTEN_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _criterion(n, result):
    return {
        "id": "AC-FOO-00" + str(n),
        "covers": "R-FOO-00" + str(n),
        "kind": "compiled",
        "result": result,
    }


def _report(results, overall):
    return {
        "component_id": "comp-foo",
        "criteria": [_criterion(i + 1, r) for i, r in enumerate(results)],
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
        "containment": None,
        "overall": overall,
    }


def _fields(report):
    return {
        "component_id": "comp-foo",
        "owners": list(OWNERS),
        "source_path": SOURCE_PATH,
        "source_hash": SOURCE_HASH,
        "verifier_version": VERIFIER_VERSION,
        "verification_report": report,
    }


def _snapshot(root):
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file()
    }


def _run(repo_root, inputs):
    before_files = _snapshot(repo_root)
    before = datetime.now(timezone.utc).replace(microsecond=0)
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    after = datetime.now(timezone.utc).replace(microsecond=0)
    after_files = _snapshot(repo_root)

    target = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert target.is_file()

    # Exactly one file written, nothing else changed.
    rel = str(Path("pipeline") / "foo" / ".sealed-provenance.json")
    added = set(after_files) - set(before_files)
    assert added == {rel}
    for k, v in before_files.items():
        assert after_files.get(k) == v

    # Nothing under gen/ or verification/.
    gen = repo_root / "gen"
    ver = repo_root / "verification"
    assert not gen.exists() or not any(p.is_file() for p in gen.rglob("*"))
    assert not ver.exists() or not any(p.is_file() for p in ver.rglob("*"))

    data = json.loads(target.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert list(data.keys()) == EXPECTED_KEYS

    written_at = data["written_at"]
    assert isinstance(written_at, str)
    assert WRITTEN_AT_RE.match(written_at)
    ts = datetime.strptime(written_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert before <= ts <= after
    return data


def _check_common(data):
    assert data["kind"] == "sealed-provenance"
    assert data["version"] == 1
    assert type(data["version"]) is int
    assert data["component_id"] == "comp-foo"
    assert data["owners"] == OWNERS
    assert data["source_path"] == SOURCE_PATH
    assert data["source_hash"] == SOURCE_HASH
    assert data["verifier_version"] == VERIFIER_VERSION


def test_all_pass_dataclass_inputs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = provenance_writer.SealedProvenanceInputs(
        **_fields(_report(["pass", "pass", "pass"], "pass"))
    )
    data = _run(repo_root, inputs)
    _check_common(data)
    assert data["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    assert list(data["characterization"].keys()) == [
        "overall",
        "criteria_passed",
        "criteria_total",
    ]
    assert type(data["characterization"]["criteria_passed"]) is int
    assert type(data["characterization"]["criteria_total"]) is int


def test_one_fail_characterization(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = provenance_writer.SealedProvenanceInputs(
        **_fields(_report(["pass", "fail", "pass"], "fail"))
    )
    data = _run(repo_root, inputs)
    _check_common(data)
    assert data["characterization"] == {
        "overall": "fail",
        "criteria_passed": 2,
        "criteria_total": 3,
    }


def test_plain_dict_inputs_and_attribute_criteria(tmp_path):
    repo_a = tmp_path / "a"
    repo_a.mkdir()
    inputs_a = provenance_writer.SealedProvenanceInputs(
        **_fields(_report(["pass", "pass", "pass"], "pass"))
    )
    data_a = _run(repo_a, inputs_a)

    repo_b = tmp_path / "b"
    repo_b.mkdir()
    report_b = _report(["pass", "pass", "pass"], "pass")
    report_b["criteria"] = [SimpleNamespace(**c) for c in report_b["criteria"]]
    inputs_b = _fields(report_b)
    data_b = _run(repo_b, inputs_b)

    _check_common(data_b)
    assert data_b["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    a = dict(data_a)
    b = dict(data_b)
    a.pop("written_at")
    b.pop("written_at")
    assert a == b
    assert list(data_a.keys()) == list(data_b.keys())