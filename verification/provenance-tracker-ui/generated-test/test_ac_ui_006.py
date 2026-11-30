# hotdocs-criterion: sha256:0d392ccd4ef2d6e6af1ab5b370400c30a5610f53199b03f59b206ffad1218b0d
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FORBIDDEN = ("fetch(", "XMLHttpRequest", "http://", "https://")


def _verification_report(component_id, overall):
    req_result = "pass" if overall == "pass" else "fail"
    crit = {
        "id": "AC-X-001",
        "covers": "R-X-001",
        "kind": "compiled",
        "result": req_result,
    }
    if req_result == "fail":
        crit["failure_detail"] = {"message": "x equals 1 failed", "expected": 1, "actual": 2}
        crit["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": [crit],
        "requirement_results": {"R-X-001": req_result},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": {"blocked": False},
        "secret_scan": {
            "scope": "full",
            "gate_version": "secret_scanner@3.1.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
    }


def _report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": _hit("comp-foo", "pass"),
            "comp-bar": _hit("comp-bar", "fail"),
            "comp-baz": {
                "hit": False,
                "reason": "no manifest",
                "verification_report": None,
                "license_scan": None,
                "secret_scan": None,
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
        "secret_scan": None,
        "not_ready_reasons": [
            "comp-bar: verification failed",
            "comp-baz: no provenance for current spec state - run hotdocs generate comp-baz",
        ],
    }


def _component_node(owner):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": False,
        "pinned_overrides": [],
        "owners": [owner],
        "documents": {},
    }


def _build_repo(repo_root):
    log_path = repo_root / "calls.log"
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(_report()) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + component_id)\n"
        "    return ['R-X-001']\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-foo": _component_node("pipeline-team"),
            "comp-bar": _component_node("pipeline-team"),
            "comp-baz": _component_node("pipeline-team"),
        },
        "edges": [
            {"from": "comp-bar", "to": "comp-foo", "kind": "depends_on"},
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    verification = repo_root / "verification"
    verification.mkdir(parents=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(graph, indent=2), encoding="utf-8"
    )
    return log_path


def _assert_no_server_needs(html):
    for token in FORBIDDEN:
        assert token not in html, "index.html contains " + repr(token)


def test_rendered_index_html_needs_no_server(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = _build_repo(repo_root)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    index = out_dir / "index.html"
    assert index.is_file()
    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()
    node_ids = sorted(field(n, "id") for n in field(snapshot, "nodes"))
    assert node_ids == ["P-ZERO-EDIT", "comp-bar", "comp-baz", "comp-foo"]

    html = index.read_text(encoding="utf-8")
    _assert_no_server_needs(html)


def test_cli_build_output_needs_no_server(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "cli-out"

    code = provenance_tracker_ui.main(
        ["track", "ui", "build", "--repo-root=" + str(repo_root), "--out", str(out_dir)]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err

    index = out_dir / "index.html"
    assert index.is_file()
    assert str(index) in captured.out or index.name in captured.out
    _assert_no_server_needs(index.read_text(encoding="utf-8"))


def test_module_exposes_no_serve_function():
    assert not hasattr(provenance_tracker_ui, "serve")
    public_serve = [
        name
        for name in dir(provenance_tracker_ui)
        if not name.startswith("_")
        and name.lower().startswith("serve")
        and callable(getattr(provenance_tracker_ui, name))
    ]
    assert public_serve == []


def test_main_serve_subcommand_is_usage_error(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    code = provenance_tracker_ui.main(["track", "ui", "serve"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Traceback" not in captured.err
    assert captured.err.splitlines()[0].startswith("usage error: ")

    code = provenance_tracker_ui.main(
        ["track", "ui", "serve", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "Traceback" not in captured.err
    assert not (repo_root / ".hotdocs" / "ui" / "index.html").exists()