# hotdocs-criterion: sha256:a3d98e9c67de7da1209426397c816c719522a2858ef61ef8a455f8dc4b03d32a
import json
import pathlib

import provenance_writer


class Slotted:
    __slots__ = ("x",)

    def __init__(self):
        self.x = 1


def _inputs(failure_detail):
    criterion = {
        "id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": failure_detail,
    }
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": "fail"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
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
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _written_criterion(repo_root):
    results = []
    for path in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        criteria = manifest["verification_report"]["criteria"]
        matching = [c for c in criteria if c["id"] == "AC-FOO-001"]
        assert len(matching) == 1
        results.append(matching[0])
    return results


def test_set_bytes_and_path_in_failure_detail_are_converted(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    failure_detail = {
        "message": "m",
        "expected": "e",
        "actual": {"b", "a"},
        "raw": b"x",
        "where": pathlib.Path("p"),
    }
    provenance_writer.write_provenance("comp-foo", _inputs(failure_detail), repo_root)

    for criterion in _written_criterion(repo_root):
        detail = criterion["failure_detail"]
        assert detail["actual"] == ["a", "b"]
        assert detail["raw"] == "x"
        assert detail["where"] == "p"


def test_slotted_actual_in_failure_detail_is_repr_string(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    failure_detail = {
        "message": "m",
        "expected": "e",
        "actual": Slotted(),
        "raw": b"x",
        "where": pathlib.Path("p"),
    }
    provenance_writer.write_provenance("comp-foo", _inputs(failure_detail), repo_root)

    for criterion in _written_criterion(repo_root):
        actual = criterion["failure_detail"]["actual"]
        assert isinstance(actual, str)
        assert actual.startswith("<")