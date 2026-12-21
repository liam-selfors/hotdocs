# hotdocs-criterion: sha256:8b912c128f8aee6562090f54c3ce87390c91ccd11c3d6245d7408f7aaa2b51cd
import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall):
    return {
        "component_id": component_id,
        "criteria": [
            {"id": "AC-X-001", "covers": "R-X-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-X-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:abc", "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": overall,
    }


def _license_scan(blocked):
    return {
        "scope": "full",
        "gate_version": "license_scanner@1.0.0",
        "blocked": blocked,
        "flagged": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_scan(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/zed/config.py", "line": 12}]
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _hit(component_id, overall, blocked, secret_flagged):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": _license_scan(blocked),
        "secret_scan": _secret_scan(secret_flagged),
        "environment_changes": [],
    }


def _verify_report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": _hit("comp-foo", "pass", False, False),
            "comp-bar": _hit("comp-bar", "fail", False, False),
            "comp-qux": _hit("comp-qux", "pass", True, False),
            "comp-zed": _hit("comp-zed", "pass", False, True),
        },
        "capabilities": {
            "P-ZERO-EDIT": {
                "hit": True,
                "capability_scenario_report": {
                    "P-ZERO-EDIT": {"overall": "fail", "scenarios": []}
                },
            },
        },
        "secret_scan": _secret_scan(False),
        "not_ready_reasons": [
            "comp-bar: verification failed",
            "comp-qux: license scan blocked",
            "P-ZERO-EDIT: capability scenarios failed",
        ],
    }


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "ok",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _write_fixture(repo_root, log_path):
    graph = {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-bar": _component_node(),
            "comp-foo": _component_node(),
            "comp-qux": _component_node(),
            "comp-zed": _component_node(),
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    verification = repo_root / "verification"
    verification.mkdir(parents=True, exist_ok=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )

    report_json = json.dumps(_verify_report())
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(report_json) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return json.loads(_REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    return []\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    raise NotImplementedError('not used by this test')\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


class _NodeCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nodes = []

    def handle_starttag(self, tag, attrs):
        self._collect(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._collect(tag, attrs)

    def _collect(self, tag, attrs):
        d = dict(attrs)
        classes = (d.get("class") or "").split()
        if "node" in classes and d.get("data-node-id") is not None:
            self.nodes.append({
                "tag": tag,
                "id": d.get("data-node-id"),
                "status": d.get("data-status"),
                "classes": classes,
            })


def test_ac_ui_002(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    log_path = tmp_path / "calls.log"
    _write_fixture(repo_root, log_path)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    expected = {
        "comp-foo": "passing",
        "comp-bar": "failing",
        "comp-qux": "failing",
        "comp-zed": "passing",
        "P-ZERO-EDIT": "failing",
    }

    nodes = field(snapshot, "nodes")
    statuses = {field(n, "id"): field(n, "status") for n in nodes}
    assert statuses == expected

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    collector = _NodeCollector()
    collector.feed(html)
    collector.close()

    for node_id, status in expected.items():
        elements = [e for e in collector.nodes if e["id"] == node_id]
        assert elements, "no node element for " + node_id
        for element in elements:
            assert element["status"] == status, (node_id, element)
            assert "status-" + status in element["classes"], (node_id, element)