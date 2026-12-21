# hotdocs-criterion: sha256:6b3ae4cfabac3da8e44dfbe64312114080059a43f8f869bea4d1b7d087bf446d
import json
from pathlib import Path

import provenance_tracker_ui


FOO_ID = "comp-foo"
OK_ID = "comp-ok"
ATTEMPT_OLD = "2026-10-01T00:00:00Z-aaaaaa"
ATTEMPT_NEW = "2026-10-02T00:00:00Z-bbbbbb"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall, requirement_results):
    criteria = []
    n = 1
    for rid, res in sorted(requirement_results.items()):
        entry = {
            "id": "AC-" + rid[2:-4] + "-" + str(n).zfill(3),
            "covers": rid,
            "kind": "compiled",
            "result": res,
        }
        if res == "fail":
            entry["failure_detail"] = {"message": "failed", "expected": 1, "actual": 0}
            entry["failure_origin"] = "implementation"
        criteria.append(entry)
        n += 1
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": dict(requirement_results),
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _license_scan():
    return {"blocked": False, "findings": []}


def _check_result(component_id, overall, requirement_results):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall, requirement_results),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
    }


def _generation_result(component_id):
    return {
        "component_id": component_id,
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


def _attempt_record(attempt_id, component_id):
    return {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": attempt_id.split("Z-")[0] + "Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": _generation_result(component_id),
        "verification": _verification_report(
            component_id, "fail", {"R-FOO-001": "pass", "R-FOO-002": "fail"}
        ),
    }


def _component_graph_node(component_id, report):
    return {
        "type": "component",
        "verification": report,
        "provenance": {"component_id": component_id},
        "size_status": "ok",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_repo(repo_root, log_path):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            FOO_ID: _check_result(FOO_ID, "fail", {"R-FOO-001": "pass", "R-FOO-002": "fail"}),
            OK_ID: _check_result(OK_ID, "pass", {"R-OK-001": "pass"}),
        },
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [FOO_ID + ": verification failed"],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = json.loads(" + repr(json.dumps(report)) + ")\n"
        "_FAILURES = json.loads(" + repr(json.dumps({FOO_ID: ["R-FOO-002"]})) + ")\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return json.loads(json.dumps(_REPORT))\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + component_id)\n"
        "    return list(_FAILURES.get(component_id, []))\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('not used in this test')\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")

    graph = {
        "nodes": {
            FOO_ID: _component_graph_node(
                FOO_ID, report["components"][FOO_ID]["verification_report"]
            ),
            OK_ID: _component_graph_node(
                OK_ID, report["components"][OK_ID]["verification_report"]
            ),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    }
    ver = repo_root / "verification"
    ver.mkdir(parents=True)
    (ver / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )

    attempts_dir = repo_root / ".hotdocs" / "attempts" / FOO_ID
    attempts_dir.mkdir(parents=True)
    # Write the newer one first so ordering cannot come from write order.
    for attempt_id in (ATTEMPT_NEW, ATTEMPT_OLD):
        (attempts_dir / (attempt_id + ".json")).write_text(
            json.dumps(_attempt_record(attempt_id, FOO_ID), indent=2) + "\n",
            encoding="utf-8",
        )


def _node(snapshot, node_id):
    matches = [n for n in field(snapshot, "nodes") if field(n, "id") == node_id]
    assert len(matches) == 1, "expected exactly one node " + node_id
    return matches[0]


def test_ac_ui_008_attempt_history_and_retry_feedback(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    _build_repo(repo_root, log_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # Snapshot: comp-foo's attempts oldest first, retry_feedback from the fake.
    foo = _node(snapshot, FOO_ID)
    assert field(foo, "status") == "failing"
    attempt_ids = [field(a, "attempt_id") for a in field(foo, "attempts")]
    assert attempt_ids == [ATTEMPT_OLD, ATTEMPT_NEW]
    assert list(field(foo, "retry_feedback")) == ["R-FOO-002"]

    ok = _node(snapshot, OK_ID)
    assert field(ok, "status") == "passing"
    assert list(field(ok, "retry_feedback")) == []

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "last_requirement_failures " + FOO_ID in calls

    # Page: comp-foo's node element.
    page = browser.open(out_dir / "index.html")
    foo_el = page.find(css='li.node[data-node-id="comp-foo"]')
    attempts_el = foo_el.find(css="[data-attempt-id]")
    assert attempts_el.count() == 2
    assert attempts_el.nth(0).attribute("data-attempt-id") == ATTEMPT_OLD
    assert attempts_el.nth(1).attribute("data-attempt-id") == ATTEMPT_NEW

    feedback_el = foo_el.find(css=".retry-feedback")
    assert feedback_el.count() == 1
    assert feedback_el.text() == "--retry-feedback=R-FOO-002"

    # A passing component's node has no retry-feedback element.
    ok_el = page.find(css='li.node[data-node-id="comp-ok"]')
    assert ok_el.count() == 1
    assert ok_el.find(css=".retry-feedback").count() == 0