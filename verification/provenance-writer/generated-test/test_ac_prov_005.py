# hotdocs-criterion: sha256:f53b8659e51c75a183f7ff219e7811cc10a95dd6239993fbdee61ed052e0f0eb
"""AC-PROV-005: a failing VerificationReport is written into the manifest in full."""

import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-widget-maker"
SLUG = "widget-maker"


def _failing_report():
    criteria = []
    requirement_results = {}
    # Many criteria, so a truncated or summarized copy cannot pass.
    for i in range(1, 41):
        cid = "AC-WIDGET-" + str(i).zfill(3)
        rid = "R-WIDGET-" + str(i).zfill(3)
        if i % 3 == 0:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {
                    "message": "result.count equals " + str(i) + " failed",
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
                    "model": "claude-sonnet-5",
                    "seed": i,
                    "prompt_version": "v1",
                    "cache_hit": (i % 2 == 0),
                },
            }
            requirement_results[rid] = "pass"
        else:
            entry = {
                "id": cid,
                "covers": rid,
                "kind": "llm-judge",
                "result": "skipped",
                "rationale": "a long rationale " + ("x" * 500) + " end " + str(i),
            }
            requirement_results[rid] = "skipped"
        criteria.append(entry)

    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": True,
        "mutation_score": 0.4375,
        "mutation_error": None,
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
                "versions": {},
                "lockfile_sha256": None,
            }
        ],
        "overall": "fail",
    }


def _inputs(report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"widget_maker.py": "def make():\n    return 1\n"},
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
        "license_scan_result": {"component_id": COMPONENT_ID, "evaluated": False,
                                "reason": "no-reference-corpus", "blocked": False,
                                "matches": []},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": []},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
    }


def _read_manifest(path):
    assert path.is_file(), "manifest missing at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_failing_verification_report_is_written_in_full(tmp_path):
    report = _failing_report()
    expected = json.loads(json.dumps(report))  # independent deep copy

    provenance_writer.write_provenance(COMPONENT_ID, _inputs(report), Path(tmp_path))

    for path in (
        tmp_path / "gen" / SLUG / ".provenance.json",
        tmp_path / "verification" / SLUG / ".provenance.json",
    ):
        manifest = _read_manifest(path)
        assert "verification_report" in manifest
        written = manifest["verification_report"]
        assert isinstance(written, dict)
        assert written["overall"] == "fail"
        assert len(written["criteria"]) == len(expected["criteria"])
        assert written["criteria"] == expected["criteria"]
        assert written["requirement_results"] == expected["requirement_results"]
        assert written == expected