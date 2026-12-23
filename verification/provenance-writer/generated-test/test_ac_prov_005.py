# hotdocs-criterion: sha256:3de8d233fabccc0cc71cdfbc510380f6d6cb7dd301dd4959e9ae490204e07c73
import copy
import dataclasses
import json
from pathlib import Path

import pytest

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch):
    return "sha256:" + ch * 64


def _full_failing_report():
    criteria = []
    requirement_results = {}
    for i in range(1, 41):
        cid = "AC-FOO-" + str(i).zfill(3)
        rid = "R-FOO-" + str(i).zfill(3)
        if i % 4 == 0:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {
                    "message": "result.value equals " + str(i) + " failed; " + ("detail " * 30).strip(),
                    "expected": i,
                    "actual": i - 1,
                },
                "failure_origin": "implementation",
            }
            requirement_results[rid] = "fail"
        elif i % 4 == 1:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "llm-judge",
                "result": "skipped",
                "rationale": None,
            }
            requirement_results[rid] = "skipped"
        elif i % 4 == 2:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "generated-test",
                "result": "pass",
                "test_authoring": {
                    "model": "gpt-5",
                    "seed": 0,
                    "prompt_version": "v1",
                    "cache_hit": False,
                },
            }
            requirement_results[rid] = "pass"
        else:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {
                    "message": "assertion failed at step " + str(i),
                    "expected": [1, 2, 3],
                    "actual": {"nested": [None, True, 1.5]},
                },
                "failure_origin": "test",
            }
            requirement_results[rid] = "fail"
        criteria.append(entry)

    survivors = ["foo.py:" + str(n) + ": a < b -> a >= b" for n in range(1, 31)]
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": True,
        "interface_drift_findings": [
            "run(a, b) is documented, but gen/foo/foo.py defines run(a)",
            "stop() is documented, but gen/foo/foo.py does not define it",
        ],
        "mutation_score": 0.5,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 60,
        "mutation_killed": 30,
        "mutation_survivors": survivors,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": _hash("a"),
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            },
            {
                "kind": "javascript",
                "path": "static/app.js",
                "definition_sha256": _hash("b"),
                "adapter_sha256": _hash("c"),
                "versions": {"node": "24.1.0"},
                "lockfile_sha256": _hash("d"),
            },
        ],
        "drivers": [
            {
                "name": "browser",
                "definition_sha256": None,
                "adapter_sha256": _hash("e"),
                "versions": {},
                "lockfile_sha256": None,
            }
        ],
        "overall": "fail",
    }


@dataclasses.dataclass
class FakeVerificationReport:
    component_id: str
    criteria: list
    requirement_results: dict
    interface_drift: bool
    interface_drift_findings: list
    mutation_score: object
    mutation_error: object
    mutation_threshold: object
    mutation_mutants: object
    mutation_killed: object
    mutation_survivors: list
    assets: list
    drivers: list
    overall: str

    def to_dict(self):
        return {f.name: copy.deepcopy(getattr(self, f.name)) for f in dataclasses.fields(self)}


def _inputs(report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": _hash("f"),
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "def run(a):\n    return a\n"},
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


@pytest.mark.parametrize("shape", ["dict", "dataclass"])
def test_failing_verification_report_is_written_in_full(tmp_path, shape):
    expected = _full_failing_report()
    assert expected["overall"] == "fail"

    if shape == "dict":
        report = copy.deepcopy(expected)
    else:
        report = FakeVerificationReport(**copy.deepcopy(expected))

    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(report), repo_root)

    expected_json = json.loads(json.dumps(expected))
    for manifest_path in (
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ):
        assert manifest_path.is_file(), str(manifest_path)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        written = field(manifest, "verification_report")
        assert isinstance(written, dict)
        assert written["overall"] == "fail"
        assert len(written["criteria"]) == len(expected_json["criteria"])
        assert written["mutation_survivors"] == expected_json["mutation_survivors"]
        assert written == expected_json