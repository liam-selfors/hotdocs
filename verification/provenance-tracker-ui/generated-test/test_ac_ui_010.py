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

TABLE = [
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


@pytest.mark.parametrize("flt,expected", TABLE)
def test_hidden_by_status_table(asset_runner, flt, expected):
    run = asset_runner("static/app.js")
    result = run("hiddenByStatus", [NODES, flt])
    assert result == expected


def test_hidden_by_status_empty_nodes(asset_runner):
    run = asset_runner("static/app.js")
    assert run("hiddenByStatus", [[], "all"]) == {}
    assert run("hiddenByStatus", [[], "passing"]) == {}


# ---------------------------------------------------------------------------
# Rendered page: five filter buttons, in order, nothing hidden on load
# ---------------------------------------------------------------------------

PASS_ID = "comp-a-pass"
FAIL_ID = "comp-b-fail"
MISS_ID = "comp-c-miss"
NONE_ID = "comp-d-none"


def _verification_report(component_id, overall):
    req = "R-X-001"
    result = "pass" if overall == "pass" else "fail"
    criterion = {
        "id": "AC-X-001",
        "covers": req,
        "kind": "generated-test",
        "result": result,
    }
    if result == "fail":
        criterion["failure_detail"] = {"message": "failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": [criterion],
        "requirement_results": {req: result},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["x.py:1: a < b -> a >= b"],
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


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": {"blocked": False},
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


def _verify_report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            PASS_ID: _hit(PASS_ID, "pass"),
            FAIL_ID: _hit(FAIL_ID, "fail"),
            MISS_ID: _miss(),
            NONE_ID: _miss(),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [
            FAIL_ID + ": verification failed",
            MISS_ID + ": no provenance for current spec state (no manifest) — run hotdocs generate " + MISS_ID,
            NONE_ID + ": no provenance for current spec state (no manifest) — run hotdocs generate " + NONE_ID,
        ],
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


def _generation_result(component_id):
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"x.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _build_repo(repo_root):
    # Fake provenance-tracker, flat-module shape.
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    log_path = repo_root / "fake-calls.log"
    source = (
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(_verify_report()) + "\n"
        "_FEEDBACK = " + repr({FAIL_ID: ["R-X-001"], MISS_ID: ["R-X-001"]}) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return dict(_REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return list(_FEEDBACK.get(component_id, []))\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise NotImplementedError('not used by this test')\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    # Corpus graph.
    graph = {
        "nodes": {
            PASS_ID: _component_node(),
            FAIL_ID: _component_node(),
            MISS_ID: _component_node(),
            NONE_ID: _component_node(),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )

    # One attempt for the "missing" component, none for "not-attempted".
    attempts_dir = repo_root / ".hotdocs" / "attempts" / MISS_ID
    attempts_dir.mkdir(parents=True)
    attempt_id = "2026-10-25T14:32:01Z-a1b2c3"
    record = {
        "attempt_id": attempt_id,
        "component_id": MISS_ID,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": _generation_result(MISS_ID),
        "verification": _verification_report(MISS_ID, "fail"),
    }
    (attempts_dir / (attempt_id + ".json")).write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    return log_path


def test_rendered_page_filter_buttons(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = _build_repo(repo_root)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert log_path.read_text(encoding="utf-8").splitlines() == ["check_readiness"]
    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses == {
        PASS_ID: "passing",
        FAIL_ID: "failing",
        MISS_ID: "missing",
        NONE_ID: "not-attempted",
    }

    index = out_dir / "index.html"
    assert index.is_file()

    page = browser.open(index)
    buttons = page.find(css="button[data-filter]")
    assert buttons.count() == 5
    filters = [buttons.nth(i).attribute("data-filter") for i in range(5)]
    assert filters == ["all", "passing", "failing", "missing", "not-attempted"]

    assert page.find(css="li.node").count() == 4
    assert page.find(css="li.node[hidden]").count() == 0
    assert page.find(css="[hidden].node").count() == 0