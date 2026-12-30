# hotdocs-criterion: sha256:8fb5de13eb0063ee7d5a6b50df2b93392b2acb5de4358c1b4d47c9ae5bd31152
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _v(component_id):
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _write_fake_tracker(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo")},
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }
    src = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    r = copy.deepcopy(REPORT)\n"
        "    if changed_ids is not None:\n"
        "        r['scope'] = " + repr("blast-radius") + "\n"
        "    return r\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {"comp-foo": {"type": "component"}},
        "edges": [],
        "aggregates": {},
    }
    v = repo_root / "verification"
    v.mkdir(parents=True, exist_ok=True)
    (v / "corpus-graph.json").write_text(json.dumps(graph), encoding="utf-8")


def test_ac_ui_011_app_js_inlined_once_as_the_only_module_script(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    _write_fake_tracker(repo_root)
    _write_corpus_graph(repo_root)

    provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    html = (out_dir / "index.html").read_bytes().decode("utf-8")

    asset_path = Path(provenance_tracker_ui.__file__).resolve().parent / "static" / "app.js"
    asset_text = asset_path.read_bytes().decode("utf-8")

    module_tag = '<script type="module">'
    assert html.count(module_tag) == 1

    script_openings = re.findall(r"<script\b", html, flags=re.IGNORECASE)
    assert len(script_openings) == 2

    snapshot_tag = '<script type="application/json" id="tracker-snapshot">'
    assert html.count(snapshot_tag) == 1

    expected_text = asset_text + "\ninit(document);\n"
    start = html.index(module_tag) + len(module_tag)
    end = start + len(expected_text)
    assert html[start:end] == expected_text
    assert html[end:].startswith("</script>")

    assert html.count(asset_text) == 1