# hotdocs-criterion: sha256:8b2739bb4f2ac72c8a79ea3dd63304366918403a90251298a7d03b6af09f7b1b
"""AC-UI-014: the page's only CSS is one <style> element inside <head>."""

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


def _write_fake_tracker(repo_root):
    report_components = {
        "comp-foo": _hit("comp-foo", "pass"),
        "comp-bar": _hit("comp-bar", "fail"),
    }
    secret = _s()
    src = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': False,\n"
        "        'components': " + repr(report_components) + ",\n"
        "        'capabilities': {},\n"
        "        'secret_scan': " + repr(secret) + ",\n"
        "        'not_ready_reasons': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-foo": {"type": "component"},
            "comp-bar": {"type": "component"},
        },
        "edges": [{"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"}],
        "aggregates": {},
    }
    d = repo_root / "verification"
    d.mkdir(parents=True, exist_ok=True)
    (d / "corpus-graph.json").write_text(json.dumps(graph), encoding="utf-8")


def test_ac_ui_014_single_style_element_in_head(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    _write_fake_tracker(repo_root)
    _write_corpus_graph(repo_root)

    provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    html = (out_dir / "index.html").read_text(encoding="utf-8")

    assert html.count("<style") == 1, "expected exactly one '<style' in the page"

    head_open = html.find("<head")
    head_close = html.find("</head>")
    style_pos = html.find("<style")
    assert head_open != -1, "no '<head' in the page"
    assert head_close != -1, "no '</head>' in the page"
    assert head_open < style_pos < head_close, (
        "the <style> element is not inside <head>"
    )

    tag_end = html.find(">", style_pos)
    assert tag_end != -1
    style_close = html.find("</style>", tag_end)
    assert style_close != -1, "the <style> element is never closed"
    assert style_close < head_close, "the <style> element closes outside <head>"
    style_text = html[tag_end + 1:style_close]
    assert ".tone-fail" in style_text
    assert "--color-bg" in style_text

    assert " style=" not in html, "a style= attribute occurs in the page"
    assert "<link" not in html, "a <link element occurs in the page"