# hotdocs-criterion: sha256:fb3be56ed7af0bc381794278a3219948a82be94e6a7cf5bd69f9886916e8eab5
import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(component_id, overall="pass"):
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


def make_l(component_id, blocked=False):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_s(flagged=False, matches=None):
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": flagged,
        "matches": list(matches or []),
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_hit(component_id, overall="pass", blocked=False, secret_scan=None):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id, overall),
        "license_scan": make_l(component_id, blocked),
        "secret_scan": secret_scan if secret_scan is not None else make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def build_report():
    zed_scan = make_s(
        flagged=True,
        matches=[
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
        ],
    )
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": make_hit("comp-foo"),
            "comp-bar": make_hit("comp-bar", overall="fail"),
            "comp-qux": make_hit("comp-qux", blocked=True),
            "comp-zed": make_hit("comp-zed", secret_scan=zed_scan),
        },
        "capabilities": {
            "P-ZERO-EDIT": {
                "hit": True,
                "reason": None,
                "capability_scenario_report": {
                    "P-ZERO-EDIT": {"overall": "fail", "scenarios": []}
                },
                "environment_changes": [],
            }
        },
        "secret_scan": make_s(),
        "not_ready_reasons": [],
        "notes": [],
    }


def write_fake_tracker(repo_root, report):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = 'whole-corpus' if changed_ids is None else 'blast-radius'\n"
        "    return report\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-foo": {"type": "component"},
            "comp-bar": {"type": "component"},
            "comp-qux": {"type": "component"},
            "comp-zed": {"type": "component"},
            "P-ZERO-EDIT": {"type": "capability"},
        },
        "edges": [],
        "aggregates": {},
    }
    path = repo_root / "verification" / "corpus-graph.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph), encoding="utf-8")


class NodeCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.nodes = []

    def handle_starttag(self, tag, attrs):
        if tag != "li":
            return
        attr_map = {}
        for name, value in attrs:
            attr_map[name] = value if value is not None else ""
        classes = attr_map.get("class", "").split()
        if "node" in classes and "data-node-id" in attr_map:
            self.nodes.append(attr_map)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def test_ac_ui_002_statuses_map_report_fields(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"

    write_fake_tracker(repo_root, build_report())
    write_corpus_graph(repo_root)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    expected = {
        "comp-foo": "passing",
        "comp-bar": "failing",
        "comp-qux": "failing",
        "comp-zed": "passing",
        "P-ZERO-EDIT": "failing",
    }

    nodes = field(snapshot, "nodes")
    statuses = {}
    for node in nodes:
        statuses[field(node, "id")] = field(node, "status")
    assert statuses == expected

    html_text = (out_dir / "index.html").read_text(encoding="utf-8")
    collector = NodeCollector()
    collector.feed(html_text)
    collector.close()

    for node_id, status in expected.items():
        matches = [n for n in collector.nodes if n.get("data-node-id") == node_id]
        assert len(matches) == 1, (node_id, matches)
        element = matches[0]
        assert element.get("data-status") == status, (node_id, element)
        classes = element.get("class", "").split()
        assert "node" in classes, (node_id, classes)
        assert "status-" + status in classes, (node_id, classes)
        other_status_classes = [
            c for c in classes
            if c.startswith("status-") and c != "status-" + status
        ]
        assert other_status_classes == [], (node_id, classes)