# hotdocs-criterion: sha256:6907685c41b4aac8ffcbdd0409b0b313a41ea7372e783aade7208604f0b4fcf6
"""AC-PROV-005: verification_report in the manifest is the full report.

Given a VerificationReport with overall "fail", when write_provenance runs,
then verification_report in the manifest contains that full report, not a
summary of it (R-PROV-005).
"""

import copy
import json

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch):
    return "sha256:" + ch * 64


def _failing_report():
    criteria = []
    requirement_results = {}
    # Many criteria with long text so that any truncation or summarizing
    # would be detectable.
    for i in range(1, 151):
        cid = "AC-FOO-" + str(i).zfill(3)
        rid = "R-FOO-" + str(i).zfill(3)
        if i % 3 == 0:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {
                    "message": "result.foo equals " + str(i) + " failed " + ("x" * 300),
                    "expected": i,
                    "actual": i - 1,
                },
                "failure_origin": "implementation",
            }
            requirement_results[rid] = "fail"
        elif i % 3 == 1:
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
                "kind": "llm-judge",
                "result": "skipped",
                "rationale": None,
            }
            requirement_results[rid] = "skipped"
        criteria.append(entry)

    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": True,
        "interface_drift_findings": [
            "run(a, b) is documented, but gen/foo/foo.py defines run(a)",
        ],
        "mutation_score": 0.5,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 40,
        "mutation_killed": 20,
        "mutation_survivors": [
            "foo.py:" + str(n) + ": a < b -> a >= b" for n in range(1, 21)
        ],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": _hash("a"),
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "fail",
    }


def _inputs(report):
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": _hash("b"),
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


def test_ac_prov_005_full_failing_report_is_recorded(tmp_path):
    report = _failing_report()
    expected = copy.deepcopy(report)

    provenance_writer.write_provenance("comp-foo", _inputs(report), tmp_path)

    paths = [
        tmp_path / "gen" / "foo" / ".provenance.json",
        tmp_path / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        recorded = field(manifest, "verification_report")
        assert isinstance(recorded, dict)
        # The full report, every key and every nested value, not a summary.
        assert recorded == expected
        assert recorded["overall"] == "fail"
        assert len(recorded["criteria"]) == 150
        assert recorded["criteria"][2]["failure_detail"]["message"] == (
            expected["criteria"][2]["failure_detail"]["message"]
        )
        assert recorded["mutation_survivors"] == expected["mutation_survivors"]