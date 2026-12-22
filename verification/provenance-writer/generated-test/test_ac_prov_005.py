# hotdocs-criterion: sha256:cce106fe3024582f8686f267ee72db2773e055ba604b4f7a794d1cb5e9bd50f6
"""AC-PROV-005: a failing VerificationReport is written into the manifest in full.

Given a VerificationReport with overall "fail"
When write_provenance runs
Then verification_report in the manifest contains that full report, not a
  summary of it
"""

import copy
import dataclasses
import json
from pathlib import Path

import pytest

import provenance_writer


COMPONENT_ID = "comp-widget"
SLUG = "widget"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _long_message(i):
    # Long, distinctive text so truncation or summarizing is detectable.
    return ("criterion " + str(i) + " failed: expected the widget to frobnicate "
            + "x" * 400 + " end-marker-" + str(i))


def _full_failing_report_dict():
    criteria = []
    requirement_results = {}
    for i in range(1, 41):
        crit_id = "AC-WIDGET-" + str(i).zfill(3)
        req_id = "R-WIDGET-" + str(i).zfill(3)
        if i % 3 == 0:
            entry = {
                "id": crit_id,
                "covers": req_id,
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {
                    "message": _long_message(i),
                    "expected": {"count": i, "items": list(range(i))},
                    "actual": [None, True, 3.5, "s" + str(i)],
                },
                "failure_origin": "implementation",
            }
            requirement_results[req_id] = "fail"
        elif i % 3 == 1:
            entry = {
                "id": crit_id,
                "covers": req_id,
                "kind": "generated-test",
                "result": "pass",
                "test_authoring": {
                    "model": "gpt-5",
                    "seed": i,
                    "prompt_version": "v1",
                    "cache_hit": False,
                },
            }
            requirement_results[req_id] = "pass"
        else:
            entry = {
                "id": crit_id,
                "covers": req_id,
                "kind": "llm-judge",
                "result": "skipped",
                "rationale": None,
            }
            requirement_results[req_id] = "fail"
        criteria.append(entry)

    survivors = ["widget.py:" + str(n) + ": a < b -> a >= b" for n in range(1, 31)]

    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": True,
        "interface_drift_findings": [
            "run(a, b) is documented, but gen/widget/widget.py defines run(a)",
            "stop() is documented, but gen/widget/widget.py does not define it",
        ],
        "mutation_score": 0.41,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 51,
        "mutation_killed": 21,
        "mutation_survivors": survivors,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "a" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            },
            {
                "kind": "javascript",
                "path": "static/app.js",
                "definition_sha256": "sha256:" + "b" * 64,
                "adapter_sha256": "sha256:" + "c" * 64,
                "versions": {"node": "24.1.0"},
                "lockfile_sha256": "sha256:" + "d" * 64,
            },
        ],
        "drivers": [
            {
                "name": "browser",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "e" * 64,
                "versions": {"chromium": "131.0"},
                "lockfile_sha256": None,
            },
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


def _inputs(report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"widget.py": "def run(a):\n    return a\n"},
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
        "gate_versions": {"compiler": "1.0.0"},
    }


def _read_manifests(repo_root):
    paths = [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for p in paths:
        assert p.is_file(), "manifest not written at " + str(p)
        manifests.append(json.loads(p.read_text(encoding="utf-8")))
    return manifests


def _assert_full_report(written, expected):
    assert isinstance(written, dict), "verification_report is not an object"
    assert field(written, "overall") == "fail"
    # Every top-level key of the report is there, none dropped, none added.
    assert sorted(written.keys()) == sorted(expected.keys())
    # Every criterion is there in full, in order, none truncated.
    assert len(written["criteria"]) == len(expected["criteria"])
    for got, want in zip(written["criteria"], expected["criteria"]):
        assert got == want
    assert written["mutation_survivors"] == expected["mutation_survivors"]
    assert written["requirement_results"] == expected["requirement_results"]
    assert written["interface_drift_findings"] == expected["interface_drift_findings"]
    # And the whole report is exactly the one handed in.
    assert written == expected


def test_failing_report_dict_written_in_full(tmp_path):
    report = _full_failing_report_dict()
    expected = copy.deepcopy(report)

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(report), tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert "verification_report" in manifest
        _assert_full_report(manifest["verification_report"], expected)


def test_failing_report_dataclass_written_in_full(tmp_path):
    expected = _full_failing_report_dict()
    report = FakeVerificationReport(**copy.deepcopy(expected))

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(report), tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert "verification_report" in manifest
        _assert_full_report(manifest["verification_report"], expected)