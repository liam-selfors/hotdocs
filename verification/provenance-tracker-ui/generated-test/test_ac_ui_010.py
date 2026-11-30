# hotdocs-criterion: sha256:49398e0af1fd928c1855d848a41a52eab89cc4b852148122f4b413c81d17b49d
import json
from pathlib import Path

import pytest

import provenance_tracker_ui


NODES = [
    {"id": "a", "status": "passing"},
    {"id": "b", "status": "failing"},
    {"id": "c", "status": "missing"},
    {"id": "d", "status": "not-attempted"},
    {"id": "e", "status": "passing"},
]

EXPECTED = [
    ("all", {"a": False, "b": False, "c": False, "d": False, "e": False}),
    ("passing", {"a": False, "b": True, "c": True, "d": True, "e": False}),
    ("failing", {"a": True, "b": False, "c": True, "d": True, "e": True}),
    ("missing", {"a": True, "b": True, "c": False, "d": True, "e": True}),
    ("not-attempted", {"a": True, "b": True, "c": True, "d": False, "e": True}),
    ("Passing", {"a": True, "b": True, "c": True, "d": True, "e": True}),
    ("bogus", {"a": True, "b": True, "c": True, "d": True, "e": True}),
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.mark.parametrize("filt,expected", EXPECTED)
def test_hidden_by_status_table(asset_runner, filt, expected):
    run = asset_runner("static/app.js")
    nodes = [dict(n) for n in NODES]
    result = run("hiddenByStatus", [nodes, filt])
    assert result == expected
    for key, value in result.items():
        assert value is expected[key]


def test_hidden_by_status_empty_nodes(asset_runner):
    run = asset_runner("static/app.js")
    assert run("hiddenByStatus", [[], "all"]) == {}
    assert run("hiddenByStatus", [[], "passing"]) == {}


# ---------------------------------------------------------------------------
# Rendered page
# ---------------------------------------------------------------------------

def _verification_report(component_id, overall):
    result = "pass" if overall == "pass" else "fail"
    criterion = {
        "id": "AC-X-001",
        "covers": "R-X-001",
        "kind": "compiled",
        "result": result,
    }
    if result == "fail":
        criterion["failure_detail"] = {"message": "x failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": [criterion],
        "requirement_results": {"R-X-001": result},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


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


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": {"blocked": False},
        "secret_scan": _secret_scan(),
    }


def _miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }


def _graph_node(component_id, verification):
    return {
        "type": "component",
        "verification": verification,
        "provenance": None,
        "size_status": "ok",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_repo(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-pass": _hit("comp-pass", "pass"),
            "comp-fail": _hit("comp-fail", "fail"),
            "comp-miss": _miss(),
            "comp-none": _miss(),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [
            "comp-fail: verification failed",
            "comp-miss: no provenance for current spec state — run hotdocs generate comp-miss",
            "comp-none: no provenance for current spec state — run hotdocs generate comp-none",
        ],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import json\n"
        "REPORT = " + repr(json.dumps(report)) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    report = json.loads(REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-fail": _graph_node("comp-fail", _verification_report("comp-fail", "fail")),
            "comp-miss": _graph_node("comp-miss", None),
            "comp-none": _graph_node("comp-none", None),
            "comp-pass": _graph_node("comp-pass", _verification_report("comp-pass", "pass")),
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
        json.dumps(graph, indent=2), encoding="utf-8"
    )

    attempt_id = "2026-10-25T143201Z-a1b2c3"
    attempt = {
        "attempt_id": attempt_id,
        "component_id": "comp-miss",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:abc",
        "generation": {
            "component_id": "comp-miss",
            "spec_bundle_hash": "sha256:abc",
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "environment", "message": "no model"},
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification": None,
    }
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-miss"
    attempts_dir.mkdir(parents=True)
    (attempts_dir / (attempt_id + ".json")).write_text(json.dumps(attempt), encoding="utf-8")


def test_rendered_filter_buttons_and_nothing_hidden(browser, tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)
    statuses = sorted(field(n, "status") if not isinstance(n, dict) else n["status"]
                      for n in field(snapshot, "nodes"))
    assert statuses == sorted(["passing", "failing", "missing", "not-attempted"])

    page = browser.open(out_dir / "index.html")

    buttons = page.find(css="button[data-filter]")
    assert buttons.count() == 5
    filters = [buttons.nth(i).attribute("data-filter") for i in range(5)]
    assert filters == ["all", "passing", "failing", "missing", "not-attempted"]

    nodes = page.find(css="li.node")
    assert nodes.count() == 4
    for i in range(4):
        assert nodes.nth(i).attribute("hidden") is None
    assert page.find(css="li.node[hidden]").count() == 0
    assert page.find(css="[data-node-id][hidden]").count() == 0