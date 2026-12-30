# hotdocs-criterion: sha256:8a75b8aa4ab01a5ce019102d62d54fdaabcc7eb9739136b54d70d1c23c9b32d3
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


OLD_ID = "2026-10-01T00:00:00Z-aaaaaa"
NEW_ID = "2026-10-02T00:00:00Z-bbbbbb"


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


def write_fake_tracker(repo_root, components, failures):
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import copy\n"
        "\n"
        "COMPONENTS = " + repr(components) + "\n"
        "SECRET_SCAN = " + repr(make_s()) + "\n"
        "FAILURES = " + repr(failures) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return {\n"
        "        'scope': 'whole-corpus' if changed_ids is None else 'blast-radius',\n"
        "        'ready': False,\n"
        "        'components': copy.deepcopy(COMPONENTS),\n"
        "        'capabilities': {},\n"
        "        'secret_scan': copy.deepcopy(SECRET_SCAN),\n"
        "        'not_ready_reasons': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return list(FAILURES.get(component_id, []))\n"
    )
    path.write_text(source, encoding="utf-8")


def write_corpus_graph(repo_root, ids):
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    graph = {
        "nodes": {i: {"type": "component"} for i in ids},
        "edges": [],
        "aggregates": {},
    }
    path.write_text(json.dumps(graph), encoding="utf-8")


def write_attempt(repo_root, component_id, attempt_id):
    directory = repo_root / ".hotdocs" / "attempts" / component_id
    directory.mkdir(parents=True, exist_ok=True)
    record = {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": attempt_id[: len("2026-10-01T00:00:00Z")],
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "generation": {},
        "verification": make_v(component_id, "fail"),
    }
    (directory / (attempt_id + ".json")).write_text(json.dumps(record), encoding="utf-8")


def find_node(snapshot, node_id):
    matches = [n for n in field(snapshot, "nodes") if field(n, "id") == node_id]
    assert len(matches) == 1
    return matches[0]


def test_ac_ui_008(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"

    components = {
        "comp-foo": make_hit("comp-foo", "fail"),
        "comp-bar": make_hit("comp-bar", "pass"),
    }
    write_fake_tracker(repo_root, components, {"comp-foo": ["R-FOO-002"]})
    write_corpus_graph(repo_root, ["comp-bar", "comp-foo"])
    # Written newest first, so order cannot come from creation order.
    write_attempt(repo_root, "comp-foo", NEW_ID)
    write_attempt(repo_root, "comp-foo", OLD_ID)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    foo = find_node(snapshot, "comp-foo")
    assert field(foo, "status") == "failing"
    attempt_ids = [field(a, "attempt_id") for a in field(foo, "attempts")]
    assert attempt_ids == [OLD_ID, NEW_ID]
    assert list(field(foo, "retry_feedback")) == ["R-FOO-002"]

    bar = find_node(snapshot, "comp-bar")
    assert field(bar, "status") == "passing"

    page = browser.open(out_dir / "index.html")

    foo_el = page.find(css='li.node[data-node-id="comp-foo"]')
    attempts_el = foo_el.find(css="[data-attempt-id]")
    assert attempts_el.count() == 2
    assert [
        attempts_el.nth(i).attribute("data-attempt-id") for i in range(2)
    ] == [OLD_ID, NEW_ID]

    feedback_el = foo_el.find(css=".retry-feedback")
    assert feedback_el.count() == 1
    assert feedback_el.text() == "--retry-feedback=R-FOO-002"

    bar_el = page.find(css='li.node[data-node-id="comp-bar"]')
    assert bar_el.find(css=".retry-feedback").count() == 0