# hotdocs-criterion: sha256:544a6d845dbf21d417edc3697a616141065a594f5daded62b693121dd1c8f3ce
import json
import pathlib

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"
CRITERION_ID = "AC-FOO-001"


class Slotted:
    __slots__ = ("x",)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_inputs(actual):
    failure_detail = {
        "message": "m",
        "expected": "e",
        "actual": actual,
        "raw": b"x",
        "where": pathlib.Path("p"),
    }
    report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {
                "id": CRITERION_ID,
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": failure_detail,
                "failure_origin": "implementation",
            }
        ],
        "requirement_results": {"R-FOO-001": "fail"},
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
        "overall": "fail",
    }
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "a" * 64,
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
        },
        "verification_report": report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def read_failure_detail(repo_root):
    path = repo_root / "verification" / SLUG / ".provenance.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    report = manifest["verification_report"]
    assert isinstance(report, dict)
    matches = [c for c in report["criteria"] if c.get("id") == CRITERION_ID]
    assert len(matches) == 1
    return matches[0]["failure_detail"]


def test_set_bytes_and_path_are_converted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = make_inputs({"b", "a"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    detail = read_failure_detail(repo_root)
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"
    assert detail["where"] == "p"
    assert detail["message"] == "m"
    assert detail["expected"] == "e"


def test_slotted_object_is_written_as_repr(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    obj = Slotted()
    obj.x = 1
    inputs = make_inputs(obj)

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    detail = read_failure_detail(repo_root)
    actual = detail["actual"]
    assert isinstance(actual, str)
    assert actual.startswith("<")