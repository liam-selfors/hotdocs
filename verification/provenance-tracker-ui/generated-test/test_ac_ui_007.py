# hotdocs-criterion: sha256:726ab20fceeb82c84aa37bc80d2e2eb2e679e94f34a8629461fc8d472a4a3a64
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id):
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
        "overall": "pass",
    }


def _license_scan(component_id):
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


def _secret_scan():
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id),
        "license_scan": _license_scan(component_id),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _base_report():
    # The node set deliberately holds only comp-bar, so "comp-foo" on the
    # blast-radius page can only come from the page stating its changed_ids.
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {"comp-bar": _hit("comp-bar")},
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_fake_tracker(repo_root, log_path):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(json.dumps(_base_report())) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(changed_ids) + '\\n')\n"
        "    report = json.loads(_REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {"comp-bar": {"type": "component"}},
        "edges": [],
        "aggregates": {},
    }
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph), encoding="utf-8")


def test_ac_ui_007_each_build_calls_check_readiness_afresh_and_states_scope(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "check_readiness_calls.jsonl"
    _write_fake_tracker(repo_root, log_path)
    _write_corpus_graph(repo_root)

    out1 = tmp_path / "out-blast"
    out2 = tmp_path / "out-whole"

    snap1 = provenance_tracker_ui.render_tracker_ui(out1, repo_root, ["comp-foo"])
    snap2 = provenance_tracker_ui.render_tracker_ui(out2, repo_root)

    # Exactly two calls, with exactly the changed_ids each build was given.
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert [json.loads(ln) for ln in lines] == [["comp-foo"], None]

    assert field(snap1, "scope") == "blast-radius"
    assert field(snap1, "changed_ids") == ["comp-foo"]
    assert field(snap2, "scope") == "whole-corpus"
    assert field(snap2, "changed_ids") is None

    page1 = browser.open(out1 / "index.html")
    text1 = page1.find(css="body").text()
    assert "blast-radius" in text1
    assert "comp-foo" in text1

    page2 = browser.open(out2 / "index.html")
    text2 = page2.find(css="body").text()
    assert "whole-corpus" in text2