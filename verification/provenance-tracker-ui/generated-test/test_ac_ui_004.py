# hotdocs-criterion: sha256:2ffeebbd2c7809a7cbdbf489840d3b702c65219779a8f1d8912674ac3b82ab81
import json
import os
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, requirement_id, criterion_id):
    return {
        "component_id": component_id,
        "criteria": [
            {"id": criterion_id, "covers": requirement_id, "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {requirement_id: "pass"},
        "interface_drift": False,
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


def _secret_scan():
    return {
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


def _license_scan():
    return {"blocked": False, "flagged": False, "matches": [], "cache_hit": False}


def _verify_report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report("comp-foo", "R-FOO-001", "AC-FOO-001"),
                "license_scan": _license_scan(),
                "secret_scan": _secret_scan(),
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
                "capability_scenario_report": {
                    "P-ZERO-EDIT": {"overall": "pass", "scenarios": []}
                },
            }
        },
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [
            "comp-bar: no provenance for current spec state (no manifest) — run hotdocs generate comp-bar"
        ],
    }


def _component_node(slug):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "ok",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {
            "component.md": "---\nid: comp-" + slug + "\ntitle: " + slug + "\nstatus: draft\nowners: [pipeline-team]\n---\n"
        },
    }


def _corpus_graph():
    return {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "VAR-FOO-URL": {"type": "var"},
            "comp-bar": _component_node("bar"),
            "comp-foo": _component_node("foo"),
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


def _write_fake_tracker(repo_root, log_path):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(json.dumps(_verify_report())) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    report = json.loads(_REPORT)\n"
        "    report['scope'] = 'whole-corpus' if changed_ids is None else 'blast-radius'\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _state(roots):
    """Map every file and directory under the roots (excluding __pycache__) to its state."""
    state = {}
    for root in roots:
        root = Path(root)
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            dp = Path(dirpath)
            state[str(dp)] = ("dir",)
            for name in filenames:
                p = dp / name
                st = p.stat()
                state[str(p)] = ("file", p.read_bytes(), st.st_mtime_ns, st.st_size)
    return state


def test_ac_ui_004_edges_and_only_index_written(tmp_path):
    repo_root = tmp_path / "repo"
    out_dir = tmp_path / "out"
    log_path = tmp_path / "calls.log"
    repo_root.mkdir()
    out_dir.mkdir()

    _write_fake_tracker(repo_root, log_path)
    (repo_root / "verification").mkdir()
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(_corpus_graph(), sort_keys=True, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )

    before = _state([repo_root, out_dir])

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    after = _state([repo_root, out_dir])

    # The fake ran: check_readiness called exactly once.
    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    # Snapshot edges: exactly depends_on and realizes, never the uses_var edge.
    edges = field(snapshot, "edges")
    got = sorted(
        (field(e, "from"), field(e, "to"), field(e, "kind")) for e in edges
    )
    assert len(edges) == 2
    assert got == [
        ("comp-foo", "P-ZERO-EDIT", "realizes"),
        ("comp-foo", "comp-bar", "depends_on"),
    ]
    assert all(field(e, "kind") != "uses_var" for e in edges)
    assert all(field(e, "to") != "VAR-FOO-URL" for e in edges)

    # Only out_dir/index.html was created or changed, ignoring __pycache__.
    index_path = str(out_dir / "index.html")
    changed = set()
    for path in set(before) | set(after):
        if before.get(path) != after.get(path):
            changed.add(path)
    assert changed == {index_path}
    assert (out_dir / "index.html").is_file()