# hotdocs-criterion: sha256:57df5ecf39ba9120133e38961bca24692ed420b24e678334b8de1d3745bc2060
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fake_tracker(repo_root, log_path):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(line + '\\n')\n"
        "\n"
        "def _miss():\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': False,\n"
        "        'components': {'comp-new': _miss(), 'comp-old': _miss()},\n"
        "        'capabilities': {},\n"
        "        'secret_scan': None,\n"
        "        'not_ready_reasons': [\n"
        "            'comp-new: no provenance for current spec state (no manifest) \\u2014 run hotdocs generate comp-new',\n"
        "            'comp-old: no provenance for current spec state (no manifest) \\u2014 run hotdocs generate comp-old',\n"
        "        ],\n"
        "    }\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": True,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-new": _component_node(),
            "comp-old": _component_node(),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    }
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _write_old_attempt(repo_root):
    attempt_id = "2026-10-25T14:32:01Z-a1b2c3"
    record = {
        "attempt_id": attempt_id,
        "component_id": "comp-old",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "generation": {
            "component_id": "comp-old",
            "spec_bundle_hash": "sha256:" + "0" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "environment", "message": "no model available"},
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification": None,
    }
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-old"
    attempts_dir.mkdir(parents=True, exist_ok=True)
    (attempts_dir / (attempt_id + ".json")).write_text(json.dumps(record, indent=2), encoding="utf-8")


def _build_repo(root, with_attempt):
    root.mkdir(parents=True, exist_ok=True)
    log_path = root.parent / (root.name + "-fake.log")
    _write_fake_tracker(root, log_path)
    _write_corpus_graph(root)
    if with_attempt:
        _write_old_attempt(root)
    return log_path


def _nodes_by_id(snapshot):
    return {field(n, "id"): n for n in field(snapshot, "nodes")}


def test_not_attempted_distinct_from_missing(tmp_path, browser):
    repo_root = tmp_path / "repo"
    log_path = _build_repo(repo_root, with_attempt=True)
    assert not (repo_root / ".hotdocs" / "attempts" / "comp-new").exists()
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert calls.count("check_readiness") == 1

    nodes = _nodes_by_id(snapshot)
    assert field(nodes["comp-new"], "status") == "not-attempted"
    assert field(nodes["comp-old"], "status") == "missing"
    assert list(field(nodes["comp-new"], "attempts")) == []
    assert len(list(field(nodes["comp-old"], "attempts"))) == 1

    index = out_dir / "index.html"
    assert index.is_file()
    page = browser.open(index)
    new_li = page.find(css='li[data-node-id="comp-new"]')
    assert new_li.attribute("data-status") == "not-attempted"
    assert "not yet attempted" in new_li.text()
    old_li = page.find(css='li[data-node-id="comp-old"]')
    assert old_li.attribute("data-status") == "missing"


def test_no_hotdocs_directory_writes_page(tmp_path):
    repo_root = tmp_path / "repo2"
    log_path = _build_repo(repo_root, with_attempt=False)
    assert not (repo_root / ".hotdocs").exists()
    out_dir = tmp_path / "out2"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert (out_dir / "index.html").is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()
    nodes = _nodes_by_id(snapshot)
    assert field(nodes["comp-new"], "status") == "not-attempted"
    assert field(nodes["comp-old"], "status") == "not-attempted"