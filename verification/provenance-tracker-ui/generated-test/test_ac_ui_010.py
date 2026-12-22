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


@pytest.mark.parametrize(
    "flt, expected",
    [
        ("all", {"a": False, "b": False, "c": False, "d": False, "e": False}),
        ("passing", {"a": False, "b": True, "c": True, "d": True, "e": False}),
        ("failing", {"a": True, "b": False, "c": True, "d": True, "e": True}),
        ("missing", {"a": True, "b": True, "c": False, "d": True, "e": True}),
        ("not-attempted", {"a": True, "b": True, "c": True, "d": False, "e": True}),
        ("Passing", {"a": True, "b": True, "c": True, "d": True, "e": True}),
        ("bogus", {"a": True, "b": True, "c": True, "d": True, "e": True}),
    ],
)
def test_hidden_by_status_table(asset_runner, flt, expected):
    run = asset_runner("static/app.js")
    nodes = [dict(n) for n in NODES]
    assert run("hiddenByStatus", [nodes, flt]) == expected


def test_hidden_by_status_empty(asset_runner):
    run = asset_runner("static/app.js")
    assert run("hiddenByStatus", [[], "all"]) == {}
    assert run("hiddenByStatus", [[], "passing"]) == {}


def _verification_report(component_id, overall):
    result = "pass" if overall == "pass" else "fail"
    criterion = {"id": "AC-X-001", "covers": "R-X-001", "kind": "compiled", "result": result}
    if result == "fail":
        criterion["failure_detail"] = {"message": "failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": [criterion],
        "requirement_results": {"R-X-001": result},
        "interface_drift": False,
        "interface_drift_findings": [],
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
    return {"blocked": False, "findings": [], "cache_hit": False}


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
    }


def _miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "ok",
        "sealed": True,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_repo(repo_root):
    ids = ["comp-fail", "comp-miss", "comp-none", "comp-pass"]

    graph = {
        "nodes": {cid: _component_node() for cid in ids},
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )

    attempt = {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": "comp-miss",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": {
            "component_id": "comp-miss",
            "spec_bundle_hash": "sha256:" + "0" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"miss.py": "x = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification": _verification_report("comp-miss", "fail"),
    }
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-miss"
    attempts_dir.mkdir(parents=True)
    (attempts_dir / "2026-10-25T14:32:01Z-a1b2c3.json").write_text(
        json.dumps(attempt, indent=2) + "\n", encoding="utf-8"
    )

    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-fail": _hit("comp-fail", "fail"),
            "comp-miss": _miss(),
            "comp-none": _miss(),
            "comp-pass": _hit("comp-pass", "pass"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [
            "comp-fail: verification failed",
            "comp-miss: no provenance for current spec state (no manifest) — run hotdocs generate comp-miss",
            "comp-none: no provenance for current spec state (no manifest) — run hotdocs generate comp-none",
        ],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    if component_id == 'comp-miss' or component_id == 'comp-fail':\n"
        "        return ['R-X-001']\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def test_rendered_page_filter_buttons(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "out"

    provenance_tracker_ui.render_tracker_ui(out_dir=out_dir, repo_root=repo_root)

    index = out_dir / "index.html"
    assert index.is_file()

    page = browser.open(index)

    buttons = page.find(css="button[data-filter]")
    assert buttons.count() == 5
    assert page.find(css="[data-filter]").count() == 5
    order = [buttons.nth(i).attribute("data-filter") for i in range(5)]
    assert order == ["all", "passing", "failing", "missing", "not-attempted"]

    nodes = page.find(css="li.node")
    assert nodes.count() == 4
    assert page.find(css="li.node[hidden]").count() == 0
    for i in range(4):
        assert nodes.nth(i).attribute("hidden") is None