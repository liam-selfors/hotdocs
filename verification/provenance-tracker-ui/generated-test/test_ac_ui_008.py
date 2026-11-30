# hotdocs-criterion: sha256:6b3ae4cfabac3da8e44dfbe64312114080059a43f8f869bea4d1b7d087bf446d
import json
from pathlib import Path

import provenance_tracker_ui


OLD_ID = "2026-10-01T00:00:00Z-aaaaaa"
NEW_ID = "2026-10-02T00:00:00Z-bbbbbb"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall, req_results, criteria):
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": req_results,
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _foo_verification():
    return _verification_report(
        "comp-foo",
        "fail",
        {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
                "failure_origin": "implementation",
            },
        ],
    )


def _ok_verification():
    return _verification_report(
        "comp-ok",
        "pass",
        {"R-OK-001": "pass"},
        [{"id": "AC-OK-001", "covers": "R-OK-001", "kind": "compiled", "result": "pass"}],
    )


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _license_scan():
    return {"blocked": False, "flagged": False, "matches": []}


def _generation(component_id):
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc",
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


def _attempt(attempt_id):
    return {
        "attempt_id": attempt_id,
        "component_id": "comp-foo",
        "timestamp": attempt_id[: len("2026-10-01T00:00:00Z")],
        "spec_bundle_hash": "sha256:abc",
        "generation": _generation("comp-foo"),
        "verification": _foo_verification(),
    }


def _verify_report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _foo_verification(),
                "license_scan": _license_scan(),
                "secret_scan": _secret_scan(),
            },
            "comp-ok": {
                "hit": True,
                "reason": None,
                "verification_report": _ok_verification(),
                "license_scan": _license_scan(),
                "secret_scan": _secret_scan(),
            },
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": ["comp-foo: verification failed"],
    }


def _component_node(verification):
    return {
        "type": "component",
        "verification": verification,
        "provenance": {"spec_bundle_hash": "sha256:abc"},
        "size_status": "ok",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_repo(repo_root, log_path):
    # corpus graph
    graph = {
        "nodes": {
            "comp-foo": _component_node(_foo_verification()),
            "comp-ok": _component_node(_ok_verification()),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2), encoding="utf-8"
    )

    # attempt records (newer written first; ordering must come from ids)
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    attempts_dir.mkdir(parents=True)
    for aid in (NEW_ID, OLD_ID):
        (attempts_dir / (aid + ".json")).write_text(
            json.dumps(_attempt(aid), indent=2), encoding="utf-8"
        )

    # fake provenance-tracker
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(_verify_report()) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log({'fn': 'check_readiness'})\n"
        "    return json.loads(json.dumps(REPORT))\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log({'fn': 'last_requirement_failures', 'component_id': component_id})\n"
        "    if component_id == 'comp-foo':\n"
        "        return ['R-FOO-002']\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _node(snapshot, node_id):
    matches = [n for n in field(snapshot, "nodes") if field(n, "id") == node_id]
    assert len(matches) == 1, matches
    return matches[0]


def test_ac_ui_008_attempt_history_and_retry_feedback(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    _build_repo(repo_root, log_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # the fake ran
    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert any(c["fn"] == "check_readiness" for c in calls)
    assert any(c["fn"] == "last_requirement_failures" and c["component_id"] == "comp-foo" for c in calls)

    # snapshot
    foo = _node(snapshot, "comp-foo")
    assert field(foo, "status") == "failing"
    attempts = field(foo, "attempts")
    assert [field(a, "attempt_id") for a in attempts] == [OLD_ID, NEW_ID]
    assert list(field(foo, "retry_feedback")) == ["R-FOO-002"]

    ok = _node(snapshot, "comp-ok")
    assert field(ok, "status") == "passing"
    assert list(field(ok, "retry_feedback")) == []

    # page
    index = out_dir / "index.html"
    assert index.is_file()
    page = browser.open(index)

    foo_sel = 'li.node[data-node-id="comp-foo"]'
    ok_sel = 'li.node[data-node-id="comp-ok"]'
    assert page.find(css=foo_sel).count() == 1
    assert page.find(css=ok_sel).count() == 1

    attempt_els = page.find(css=foo_sel + " [data-attempt-id]")
    assert attempt_els.count() == 2
    assert attempt_els.nth(0).attribute("data-attempt-id") == OLD_ID
    assert attempt_els.nth(1).attribute("data-attempt-id") == NEW_ID

    feedback = page.find(css=foo_sel + " .retry-feedback")
    assert feedback.count() == 1
    assert feedback.text() == "--retry-feedback=R-FOO-002"

    assert page.find(css=ok_sel + " .retry-feedback").count() == 0