# hotdocs-criterion: sha256:57df5ecf39ba9120133e38961bca24692ed420b24e678334b8de1d3745bc2060
"""AC-UI-005: a provenance miss with no AttemptRecord renders as "not-attempted".

Covers R-UI-005.
"""

import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fake_provenance_tracker(repo_root, log_path):
    """Flat-module fake of comp-provenance-tracker under <repo_root>/gen/."""
    src = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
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
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': False,\n"
        "        'components': {'comp-new': _miss(), 'comp-old': _miss()},\n"
        "        'capabilities': {},\n"
        "        'secret_scan': None,\n"
        "        'not_ready_reasons': [\n"
        "            'comp-new: no provenance for current spec state (no manifest) "
        "\\u2014 run hotdocs generate comp-new',\n"
        "            'comp-old: no provenance for current spec state (no manifest) "
        "\\u2014 run hotdocs generate comp-old',\n"
        "        ],\n"
        "    }\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
    )
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": False,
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
    path.write_text(
        json.dumps(graph, sort_keys=True, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


def _attempt_record():
    attempt_id = "2026-10-25T14:32:01Z-a1b2c3"
    return attempt_id, {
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
            "model_call_error": {"category": "network", "message": "connection reset"},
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


def _build_repo(tmp_path, with_attempts):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"
    _write_fake_provenance_tracker(repo_root, log_path)
    _write_corpus_graph(repo_root)
    if with_attempts:
        attempt_id, record = _attempt_record()
        old_dir = repo_root / ".hotdocs" / "attempts" / "comp-old"
        old_dir.mkdir(parents=True)
        (old_dir / (attempt_id + ".json")).write_text(
            json.dumps(record, indent=2), encoding="utf-8"
        )
        assert not (repo_root / ".hotdocs" / "attempts" / "comp-new").exists()
    else:
        assert not (repo_root / ".hotdocs").exists()
    return repo_root, log_path


def _statuses(snapshot):
    nodes = field(snapshot, "nodes")
    return {field(n, "id"): field(n, "status") for n in nodes}


def test_ac_ui_005_not_attempted_vs_missing(tmp_path, browser):
    repo_root, log_path = _build_repo(tmp_path, with_attempts=True)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()

    statuses = _statuses(snapshot)
    assert statuses["comp-new"] == "not-attempted"
    assert statuses["comp-old"] == "missing"

    index = out_dir / "index.html"
    assert index.is_file()

    page = browser.open(index)
    new_node = page.find(css='li[data-node-id="comp-new"]')
    assert "not yet attempted" in new_node.text()
    assert new_node.attribute("data-status") == "not-attempted"

    old_node = page.find(css='li[data-node-id="comp-old"]')
    assert old_node.attribute("data-status") == "missing"


def test_ac_ui_005_no_hotdocs_directory(tmp_path):
    repo_root, _log_path = _build_repo(tmp_path, with_attempts=False)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert (out_dir / "index.html").is_file()
    statuses = _statuses(snapshot)
    assert statuses["comp-new"] == "not-attempted"
    assert statuses["comp-old"] == "not-attempted"