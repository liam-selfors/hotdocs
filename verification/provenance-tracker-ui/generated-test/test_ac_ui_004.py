# hotdocs-criterion: sha256:2ffeebbd2c7809a7cbdbf489840d3b702c65219779a8f1d8912674ac3b82ab81
import hashlib
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

SECRET_SCAN = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

VERIFY_REPORT = {
    "scope": "whole-corpus",
    "ready": False,
    "components": {
        "comp-foo": {
            "hit": True,
            "reason": None,
            "verification_report": VERIFICATION_REPORT,
            "license_scan": {"blocked": False, "findings": []},
            "secret_scan": SECRET_SCAN,
            "environment_changes": [],
        },
        "comp-bar": {
            "hit": False,
            "reason": "no manifest",
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "environment_changes": [],
        },
    },
    "capabilities": {
        "P-ZERO-EDIT": {
            "hit": True,
            "reason": None,
            "capability_scenario_report": {"P-ZERO-EDIT": {"overall": "pass", "scenarios": []}},
            "environment_changes": [],
        },
    },
    "secret_scan": None,
    "not_ready_reasons": [
        "comp-bar: no provenance for current spec state (no manifest) — run hotdocs generate comp-bar"
    ],
}


def component_node():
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


CORPUS_GRAPH = {
    "nodes": {
        "P-ZERO-EDIT": {"type": "capability"},
        "VAR-FOO-URL": {"type": "var"},
        "comp-bar": component_node(),
        "comp-foo": component_node(),
    },
    "edges": [
        {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
        {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
        {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
    ],
    "aggregates": {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    },
}


def write_fake_tracker(repo_root, log_path):
    src = (
        "import json\n"
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = json.loads(" + repr(json.dumps(VERIFY_REPORT)) + ")\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
    )
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True)
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def snapshot_tree(root):
    files = {}
    dirs = set()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_dir():
            dirs.add(str(rel))
        elif p.is_file():
            data = p.read_bytes()
            st = p.stat()
            files[str(rel)] = (hashlib.sha256(data).hexdigest(), st.st_size, st.st_mtime_ns)
    return files, dirs


def test_ac_ui_004(tmp_path):
    repo_root = tmp_path / "repo"
    out_dir = tmp_path / "out"
    log_path = tmp_path / "fake-log.txt"
    repo_root.mkdir()
    out_dir.mkdir()

    write_fake_tracker(repo_root, log_path)
    (repo_root / "verification").mkdir()
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(CORPUS_GRAPH, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )

    before_repo = snapshot_tree(repo_root)
    before_out = snapshot_tree(out_dir)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # The fake ran.
    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    # Edges: exactly depends_on and realizes, never the uses_var edge.
    edges = field(snapshot, "edges")
    got = sorted(
        (field(e, "from"), field(e, "to"), field(e, "kind")) for e in edges
    )
    assert len(edges) == 2
    assert got == sorted([
        ("comp-foo", "comp-bar", "depends_on"),
        ("comp-foo", "P-ZERO-EDIT", "realizes"),
    ])
    assert all(k != "uses_var" for (_, _, k) in got)
    assert all(t != "VAR-FOO-URL" for (_, t, _) in got)

    # Nothing under repo_root created or changed.
    after_repo = snapshot_tree(repo_root)
    assert after_repo == before_repo

    # Under out_dir, only index.html was created.
    after_out_files, after_out_dirs = snapshot_tree(out_dir)
    before_out_files, before_out_dirs = before_out
    assert before_out_files == {}
    assert sorted(after_out_files) == ["index.html"]
    assert after_out_dirs == before_out_dirs
    assert (out_dir / "index.html").is_file()