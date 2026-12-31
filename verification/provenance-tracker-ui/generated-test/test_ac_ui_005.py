# hotdocs-criterion: sha256:653aaf43779fe7f2b352dd8d419097d48e0d67e9fc84e05940936087a5c0d8ca
"""AC-UI-005: a provenance miss with no AttemptRecord renders as not-attempted.

Covers: R-UI-005
"""

import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SECRET_SCAN = {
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


def _miss():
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


def _verification_report(component_id, overall):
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


def _report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-new": _miss(),
            "comp-old": _miss(),
        },
        "capabilities": {},
        "secret_scan": SECRET_SCAN,
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_fake_tracker(repo_root):
    report = _report()
    src = (
        "import copy\n"
        "\n"
        "_REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    report = copy.deepcopy(_REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-new": {"type": "component"},
            "comp-old": {"type": "component"},
        },
        "edges": [],
        "aggregates": {},
    }
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, indent=2), encoding="utf-8")


def _write_attempt(repo_root, component_id):
    attempt_id = "2026-10-25T14:32:01Z-a1b2c3"
    record = {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "generation": {},
        "verification": _verification_report(component_id, "fail"),
    }
    path = repo_root / ".hotdocs" / "attempts" / component_id / (attempt_id + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fake_tracker(repo_root)
    _write_corpus_graph(repo_root)
    return repo_root


def _statuses(snapshot):
    nodes = field(snapshot, "nodes")
    return {field(n, "id"): field(n, "status") for n in nodes}


def test_ac_ui_005_not_attempted_distinct_from_missing(tmp_path, browser):
    repo_root = _build_repo(tmp_path)
    _write_attempt(repo_root, "comp-old")
    assert not (repo_root / ".hotdocs" / "attempts" / "comp-new").exists()

    out_dir = tmp_path / "out"
    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    statuses = _statuses(snapshot)
    assert statuses["comp-new"] == "not-attempted"
    assert statuses["comp-old"] == "missing"

    index = out_dir / "index.html"
    assert index.is_file()

    page = browser.open(index)
    node_text = page.find(css='li.node[data-node-id="comp-new"]').text()
    assert "not yet attempted" in node_text


def test_ac_ui_005_no_hotdocs_directory_writes_page(tmp_path):
    repo_root = _build_repo(tmp_path)
    assert not (repo_root / ".hotdocs").exists()

    out_dir = tmp_path / "out"
    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert (out_dir / "index.html").is_file()
    statuses = _statuses(snapshot)
    assert statuses["comp-new"] == "not-attempted"
    assert statuses["comp-old"] == "not-attempted"