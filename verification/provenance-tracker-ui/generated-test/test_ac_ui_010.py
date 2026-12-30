# hotdocs-criterion: sha256:ecdcb664cfd854f2a51f00880e33e21015642fac3b139349434edbed7d33bf83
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


@pytest.mark.parametrize("filter_value,expected", TABLE)
def test_hidden_by_status_table(asset_runner, filter_value, expected):
    run = asset_runner("static/app.js")
    result = run("hiddenByStatus", [NODES, filter_value])
    assert result == expected


def test_hidden_by_status_empty_nodes(asset_runner):
    run = asset_runner("static/app.js")
    assert run("hiddenByStatus", [[], "all"]) == {}
    assert run("hiddenByStatus", [[], "passing"]) == {}


# ---------------------------------------------------------------------------
# Rendered page
# ---------------------------------------------------------------------------

HASH = "sha256:" + "a" * 64


def make_v(component_id, overall):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def make_l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id, overall),
        "license_scan": make_l(component_id),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def make_miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


PASSING_ID = "comp-alpha"
FAILING_ID = "comp-beta"
MISSING_ID = "comp-gamma"
NOT_ATTEMPTED_ID = "comp-delta"


def build_repo(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            PASSING_ID: make_hit(PASSING_ID, "pass"),
            FAILING_ID: make_hit(FAILING_ID, "fail"),
            MISSING_ID: make_miss(),
            NOT_ATTEMPTED_ID: make_miss(),
        },
        "capabilities": {},
        "secret_scan": make_s(),
        "not_ready_reasons": [],
        "notes": [],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "import json\n"
        "\n"
        "_REPORT_JSON = " + repr(json.dumps(report)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return json.loads(_REPORT_JSON)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")

    graph = {
        "nodes": {
            PASSING_ID: {"type": "component"},
            FAILING_ID: {"type": "component"},
            MISSING_ID: {"type": "component"},
            NOT_ATTEMPTED_ID: {"type": "component"},
        },
        "edges": [],
        "aggregates": {},
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph), encoding="utf-8"
    )

    attempt_id = "2026-10-25T14:32:01Z-aaaaaa"
    attempt = {
        "attempt_id": attempt_id,
        "component_id": MISSING_ID,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": HASH,
        "generation": {},
        "verification": make_v(MISSING_ID, "fail"),
    }
    attempts_dir = repo_root / ".hotdocs" / "attempts" / MISSING_ID
    attempts_dir.mkdir(parents=True)
    (attempts_dir / (attempt_id + ".json")).write_text(
        json.dumps(attempt), encoding="utf-8"
    )


def test_rendered_page_filter_buttons_and_no_hidden_nodes(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    build_repo(repo_root)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses == {
        PASSING_ID: "passing",
        FAILING_ID: "failing",
        MISSING_ID: "missing",
        NOT_ATTEMPTED_ID: "not-attempted",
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
    for node_id in (PASSING_ID, FAILING_ID, MISSING_ID, NOT_ATTEMPTED_ID):
        element = page.find(css='li.node[data-node-id="' + node_id + '"]')
        assert element.attribute("hidden") is None