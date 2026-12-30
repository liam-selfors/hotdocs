# hotdocs-criterion: sha256:ed7635ddb7add582cb480adaa7de170bafe679a8f14511d9f4af900ceecd14b9
"""AC-PROV-023: every value write_provenance writes is first converted as
specs/architecture/json-values.md gives, so a set, bytes, a Path or a slotted
object in a failing criterion's failure_detail never makes the write raise
(R-PROV-021)."""

import json
import pathlib

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"
CRITERION_ID = "AC-FOO-004"


class Slotted:
    __slots__ = ("x",)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch):
    return "sha256:" + ch * 64


def _inputs(actual):
    failing = {
        "id": CRITERION_ID,
        "covers": "R-FOO-004",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {
            "message": "m",
            "expected": "e",
            "actual": actual,
            "raw": b"x",
            "where": pathlib.Path("p"),
        },
    }
    report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            failing,
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-004": "fail"},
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
        "overall": "fail",
    }
    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": _hash("a"),
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    return {
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _failing_detail(repo_root):
    path = repo_root / "verification" / SLUG / ".provenance.json"
    assert path.is_file(), "no verification manifest at " + str(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    report = manifest["verification_report"]
    assert isinstance(report, dict)
    matches = [c for c in report["criteria"] if c.get("id") == CRITERION_ID]
    assert len(matches) == 1, matches
    detail = matches[0]["failure_detail"]
    assert isinstance(detail, dict)
    return detail


def test_set_bytes_and_path_are_converted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs({"b", "a"}), repo_root)

    detail = _failing_detail(repo_root)
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"
    assert detail["where"] == "p"
    assert detail["message"] == "m"
    assert detail["expected"] == "e"


def test_slotted_object_becomes_its_repr(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(Slotted()), repo_root)

    detail = _failing_detail(repo_root)
    actual = detail["actual"]
    assert isinstance(actual, str)
    assert actual.startswith("<")