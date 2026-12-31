# hotdocs-criterion: sha256:096ddb03183d107ad413eb8579a1048fb917fbf6b25f37a7d0a199387aeb14ae
import hashlib
import json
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


def _report():
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {
            "comp-foo": _hit("comp-foo"),
            "comp-bar": _hit("comp-bar"),
        },
        "capabilities": {
            "P-ZERO-EDIT": {
                "hit": True,
                "reason": None,
                "capability_scenario_report": {
                    "P-ZERO-EDIT": {"overall": "pass", "scenarios": []}
                },
                "environment_changes": [],
            }
        },
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_fake_tracker(repo_root):
    report_json = json.dumps(_report(), sort_keys=True)
    source = (
        "import json\n"
        "\n"
        "_REPORT_JSON = " + repr(report_json) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    report = json.loads(_REPORT_JSON)\n"
        "    if changed_ids is not None:\n"
        "        report['scope'] = " + repr("blast-radius") + "\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-foo": {"type": "component"},
            "comp-bar": {"type": "component"},
            "P-ZERO-EDIT": {"type": "capability"},
            "VAR-FOO-URL": {"type": "var"},
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
            {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {},
    }
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph, indent=2), encoding="utf-8")


def _snapshot(*roots):
    result = {}
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if "__pycache__" in p.parts:
                continue
            if p.is_file():
                st = p.stat()
                digest = hashlib.sha256(p.read_bytes()).hexdigest()
                result[p.resolve()] = (digest, st.st_mtime_ns, st.st_size)
    return result


def test_ac_ui_004_edges_only_within_report_and_only_index_written(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"

    _write_fake_tracker(repo_root)
    _write_corpus_graph(repo_root)

    before = _snapshot(repo_root, out_dir)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    after = _snapshot(repo_root, out_dir)

    edges = field(snapshot, "edges")
    got = sorted(
        (field(e, "from"), field(e, "to"), field(e, "kind")) for e in edges
    )
    expected = sorted(
        [
            ("comp-foo", "comp-bar", "depends_on"),
            ("comp-foo", "P-ZERO-EDIT", "realizes"),
        ]
    )
    assert got == expected
    assert len(edges) == 2
    assert all(field(e, "kind") != "uses_var" for e in edges)
    assert all(field(e, "to") != "VAR-FOO-URL" for e in edges)

    index = (out_dir / "index.html").resolve()
    assert index.is_file()

    created_or_changed = sorted(
        str(p) for p, info in after.items() if before.get(p) != info
    )
    removed = sorted(str(p) for p in before if p not in after)
    assert created_or_changed == [str(index)]
    assert removed == []