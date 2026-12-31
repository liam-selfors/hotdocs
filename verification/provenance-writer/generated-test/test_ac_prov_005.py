# hotdocs-criterion: sha256:13ff4635d2abafd571e69826219ae2c354628c741d09c3557b4bbbd575575974
"""AC-PROV-005: a failing VerificationReport is copied into the manifest in full.

Covers: R-PROV-005
"""

import copy
import json

import provenance_writer


SLUG = "foo"
COMPONENT_ID = "comp-" + SLUG


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _failing_report():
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
                    "message": "result.foo equals " + str(i) + " failed",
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
                "kind": "generated-test",
                "result": "pass",
                "test_authoring": {
                    "model": "claude-sonnet-5",
                    "seed": i,
                    "prompt_version": "v1",
                    "cache_hit": False,
                },
            }
            requirement_results[rid] = "pass"
        elif i % 4 == 2:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "llm-judge",
                "result": "skipped",
                "rationale": None,
            }
            requirement_results[rid] = "skipped"
        else:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {
                    "message": "assertion failed in criterion " + cid,
                    "expected": {"rows": [1, 2, 3], "label": "x" * 50},
                    "actual": {"rows": [1, 2], "label": None},
                },
                "failure_origin": "test",
            }
            requirement_results[rid] = "fail"
        criteria.append(entry)

    survivors = [
        "foo.py:" + str(n) + ": a < b -> a >= b" for n in range(10, 60)
    ]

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
        "mutation_mutants": 100,
        "mutation_killed": 50,
        "mutation_survivors": survivors,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "a" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "containment": "contained by sandbox-exec",
        "overall": "fail",
    }


def _inputs(report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "b" * 64,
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
        "gate_versions": {},
    }


def test_ac_prov_005_failing_report_written_in_full(tmp_path):
    report = _failing_report()
    expected = json.loads(json.dumps(copy.deepcopy(report)))

    result = provenance_writer.write_provenance(COMPONENT_ID, _inputs(report), tmp_path)
    assert result is None

    paths = [
        tmp_path / "gen" / SLUG / ".provenance.json",
        tmp_path / "verification" / SLUG / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert "verification_report" in manifest
        written = manifest["verification_report"]
        assert isinstance(written, dict)
        assert written["overall"] == "fail"
        assert len(written["criteria"]) == len(expected["criteria"])
        assert written["mutation_survivors"] == expected["mutation_survivors"]
        assert written == expected