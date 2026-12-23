# hotdocs-criterion: sha256:26686e41816c70990b55105c9d758fe0370c9610d92d3a70617c116ac848dde3
import json
import pathlib

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"
CRITERION_ID = "AC-FOO-001"


class S:
    __slots__ = ("x",)


def _report(actual):
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {
                "id": CRITERION_ID,
                "covers": "R-FOO-001",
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


def _inputs(actual):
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
        "verification_report": _report(actual),
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _failure_detail(repo_root):
    path = repo_root / "verification" / SLUG / ".provenance.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    report = manifest["verification_report"]
    assert isinstance(report, dict)
    matches = [c for c in report["criteria"] if c["id"] == CRITERION_ID]
    assert len(matches) == 1
    return matches[0]["failure_detail"]


def test_set_bytes_and_path_are_converted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs({"b", "a"}), repo_root)

    detail = _failure_detail(repo_root)
    assert detail["message"] == "m"
    assert detail["expected"] == "e"
    assert detail["actual"] == ["a", "b"]
    assert detail["raw"] == "x"
    assert detail["where"] == "p"


def test_slotted_object_becomes_repr_string(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(S()), repo_root)

    detail = _failure_detail(repo_root)
    actual = detail["actual"]
    assert isinstance(actual, str)
    assert actual.startswith("<")