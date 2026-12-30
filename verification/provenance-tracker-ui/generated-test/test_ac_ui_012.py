# hotdocs-criterion: sha256:52b423317c1af6750b552c33d7e84aea07f6e607efc0981877a5b7d883ed5f60
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _v(component_id, overall):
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


def _l(component_id):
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


def _s():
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


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id, overall),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _build_repo(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": _hit("comp-foo", "pass"),
            "comp-bar": _hit("comp-bar", "fail"),
        },
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "_REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    result = copy.deepcopy(_REPORT)\n"
        "    if changed_ids is not None:\n"
        "        result['scope'] = " + repr("blast-radius") + "\n"
        "    return result\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-foo": {"type": "component"},
            "comp-bar": {"type": "component"},
        },
        "edges": [{"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"}],
        "aggregates": {},
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph), encoding="utf-8"
    )


def _visible_node_ids(page):
    nodes = page.find(css="li.node")
    ids = []
    for i in range(nodes.count()):
        element = nodes.nth(i)
        if element.visible():
            ids.append(element.attribute("data-node-id"))
    return ids


def test_ac_ui_012_failing_filter_then_all(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "out"

    provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    page = browser.open(out_dir / "index.html")
    assert page.find(css="li.node").count() == 2

    page.find(role="button", name="failing").click()

    visible = _visible_node_ids(page)
    assert visible == ["comp-bar"]
    bar_text = page.find(css='li.node[data-node-id="comp-bar"]').text()
    assert "comp-bar" in bar_text
    assert page.find(css='li.node[data-node-id="comp-foo"]').visible() is False

    page.find(role="button", name="all").click()

    visible_after = _visible_node_ids(page)
    assert sorted(visible_after) == ["comp-bar", "comp-foo"]
    assert "comp-foo" in page.find(css='li.node[data-node-id="comp-foo"]').text()
    assert "comp-bar" in page.find(css='li.node[data-node-id="comp-bar"]').text()

    assert page.console_errors() == []
    assert page.blocked_requests() == []