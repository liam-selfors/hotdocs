# hotdocs-criterion: sha256:b5d8722296287c483ed5b9feeee9114ea46131dbb1f7efd9035c71f2de3e7231
import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _PageScan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = 0
        self.hrefs = []
        self.scripts = []
        self._current = None

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs)
        if tag == "script" and self._current is not None:
            self.scripts.append(self._current)
            self._current = None

    def _start(self, tag, attrs):
        if tag == "form":
            self.forms += 1
        for name, value in attrs:
            if name == "href":
                self.hrefs.append(value)
        if tag == "script":
            self._current = {"attrs": dict(attrs), "text": ""}

    def handle_data(self, data):
        if self._current is not None:
            self._current["text"] += data

    def handle_endtag(self, tag):
        if tag == "script" and self._current is not None:
            self.scripts.append(self._current)
            self._current = None


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {"message": "x equals 5 failed", "expected": 5, "actual": 3},
                "failure_origin": "implementation",
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "fake_calls.log"

    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": {"blocked": False},
                "secret_scan": _secret_scan(),
            }
        },
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [
            "comp-foo: verification failed for current spec state \u2014 run hotdocs generate comp-foo"
        ],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "import copy\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('check_readiness\\n')\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('last_requirement_failures ' + component_id + '\\n')\n"
        "    if component_id == " + repr("comp-foo") + ":\n"
        "        return " + repr(["R-FOO-002"]) + "\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-foo": {
                "type": "component",
                "verification": _verification_report(),
                "provenance": {"component_id": "comp-foo"},
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {},
            }
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph, indent=2), encoding="utf-8"
    )
    return repo_root, log_path


def test_ac_ui_003_page_has_no_actions_and_exactly_two_scripts(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # Precondition: the fake ran and the page is for a failing component
    # with non-empty retry_feedback.
    assert log_path.read_text(encoding="utf-8").splitlines().count("check_readiness") == 1
    nodes = field(snapshot, "nodes")
    foo = [n for n in nodes if field(n, "id") == "comp-foo"]
    assert len(foo) == 1
    assert field(foo[0], "status") == "failing"
    assert list(field(foo[0], "retry_feedback")) == ["R-FOO-002"]

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    scan = _PageScan()
    scan.feed(html)
    scan.close()

    # No <form> element.
    assert scan.forms == 0

    # No href leaving the page.
    for href in scan.hrefs:
        assert href is not None and href.startswith("#"), href

    # Exactly two script elements.
    assert len(scan.scripts) == 2, [s["attrs"] for s in scan.scripts]

    data_blocks = [s for s in scan.scripts if s["attrs"].get("id") == "tracker-snapshot"]
    module_scripts = [s for s in scan.scripts if s["attrs"].get("type") == "module"]
    assert len(data_blocks) == 1
    assert len(module_scripts) == 1
    assert data_blocks[0] is not module_scripts[0]

    # The data block is JSON data.
    json.loads(data_blocks[0]["text"])

    # The module script is app.js's text followed by "\ninit(document);\n".
    app_js = (
        Path(provenance_tracker_ui.__file__).parent / "static" / "app.js"
    ).read_text(encoding="utf-8")
    assert module_scripts[0]["text"] == app_js + "\ninit(document);\n"