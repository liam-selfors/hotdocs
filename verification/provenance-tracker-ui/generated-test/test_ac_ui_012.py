# hotdocs-criterion: sha256:9921fe2083cbec02e3e268ce30e8d29827bf4da581de71f78b548f7ed15d18f5
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall):
    req_result = "pass" if overall == "pass" else "fail"
    return {
        "component_id": component_id,
        "criteria": [
            {
                "id": "AC-X-001",
                "covers": "R-X-001",
                "kind": "compiled",
                "result": req_result,
            }
        ],
        "requirement_results": {"R-X-001": req_result},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _license_scan():
    return {"blocked": False, "matches": []}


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


def _provenance_hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
    }


def _write_fake_tracker(repo_root, log_path):
    changed_note = "blast-radius"
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": _provenance_hit("comp-foo", "pass"),
            "comp-bar": _provenance_hit("comp-bar", "fail"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": ["comp-bar: verification failed"],
    }
    report_json = json.dumps(report)
    src = (
        "import json\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(report_json) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    report = json.loads(_REPORT)\n"
        "    if changed_ids is not None:\n"
        "        report['scope'] = " + repr(changed_note) + "\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise NotImplementedError('not used by this test')\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    mod_dir = repo_root / "gen" / "provenance-tracker"
    mod_dir.mkdir(parents=True, exist_ok=True)
    (mod_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")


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


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-bar": _component_node(),
            "comp-foo": _component_node(),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    vdir = repo_root / "verification"
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


def _visible_nodes(page):
    nodes = page.find(css="li.node")
    n = nodes.count()
    result = []
    for i in range(n):
        el = nodes.nth(i)
        node_id = el.attribute("data-node-id")
        if el.visible():
            result.append((node_id, el.text()))
    return n, result


def test_ac_ui_012(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    _write_fake_tracker(repo_root, log_path)
    _write_corpus_graph(repo_root)

    out_dir = tmp_path / "out"
    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # The fake ran.
    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()

    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses.get("comp-foo") == "passing"
    assert statuses.get("comp-bar") == "failing"

    index = out_dir / "index.html"
    assert index.is_file()
    page = browser.open(index)

    page.find(role="button", name="failing").click()

    count, visible = _visible_nodes(page)
    assert count == 2
    visible_texts = [t for _, t in visible]
    assert len(visible_texts) == 1, visible
    assert "comp-bar" in visible_texts[0]
    assert "comp-foo" not in visible_texts[0]
    assert [nid for nid, _ in visible] == ["comp-bar"]

    page.find(role="button", name="all").click()

    count, visible = _visible_nodes(page)
    assert count == 2
    assert sorted(nid for nid, _ in visible) == ["comp-bar", "comp-foo"]
    visible_texts = [t for _, t in visible]
    assert any("comp-bar" in t for t in visible_texts)
    assert any("comp-foo" in t for t in visible_texts)

    assert page.console_errors() == []
    assert page.blocked_requests() == []