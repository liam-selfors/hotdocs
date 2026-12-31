# hotdocs-criterion: sha256:359774115c4ccacabb8304de094d521c94ff9d709b4fc269eea10c3e4080728a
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


def _write_fixture(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo")},
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = " + repr("blast-radius") + " if changed_ids is not None else " + repr("whole-corpus") + "\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {"comp-foo": {"type": "component"}},
        "edges": [],
        "aggregates": {},
    }
    ver = repo_root / "verification"
    ver.mkdir(parents=True)
    (ver / "corpus-graph.json").write_text(json.dumps(graph), encoding="utf-8")


def test_ac_ui_006_page_needs_no_server(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)
    assert [field(n, "id") if not isinstance(n, dict) else n["id"] for n in field(snapshot, "nodes")] == ["comp-foo"]

    index = out_dir / "index.html"
    assert index.is_file()
    html = index.read_text(encoding="utf-8")

    assert "fetch(" not in html
    assert "XMLHttpRequest" not in html
    assert "http://" not in html
    assert "https://" not in html

    assert not hasattr(provenance_tracker_ui, "serve")


def test_ac_ui_006_serve_subcommand_is_usage_error(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)
    out_dir = tmp_path / "out"

    code = provenance_tracker_ui.main(
        ["track", "ui", "serve", "--repo-root", str(repo_root), "--out", str(out_dir)]
    )
    assert code == 2
    assert not (out_dir / "index.html").exists()

    code_bare = provenance_tracker_ui.main(["track", "ui", "serve"])
    assert code_bare == 2