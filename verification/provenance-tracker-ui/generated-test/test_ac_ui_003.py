# hotdocs-criterion: sha256:d6c05933610acfa631509eed2f2829b44de83b1d0f2bcc634bdb2a3010923970
"""AC-UI-003: the tracker page has no form, no external href, and exactly
two script elements: the tracker-snapshot JSON data block and one module
script whose text is static/app.js followed by "\\ninit(document);\\n"."""

import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _v(component_id, overall, criteria=None, requirement_results=None):
    return {
        "component_id": component_id,
        "criteria": criteria if criteria is not None else [],
        "requirement_results": requirement_results if requirement_results is not None else {},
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


def _hit(component_id, verification_report):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report,
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _failing_v():
    return _v(
        "comp-foo",
        "fail",
        criteria=[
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
        requirement_results={"R-FOO-001": "pass", "R-FOO-002": "fail"},
    )


def _build_repo(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-bar": _hit("comp-bar", _v("comp-bar", "pass")),
            "comp-foo": _hit("comp-foo", _failing_v()),
        },
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [
            "comp-foo: verification failed — run hotdocs generate comp-foo --retry-feedback=R-FOO-002"
        ],
        "notes": [],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "FEEDBACK = " + repr({"comp-foo": ["R-FOO-002"]}) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    if changed_ids is not None:\n"
        "        report['scope'] = 'blast-radius'\n"
        "    return report\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return list(FEEDBACK.get(component_id, []))\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-bar": {"type": "component"},
            "comp-foo": {"type": "component"},
        },
        "edges": [],
        "aggregates": {},
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph), encoding="utf-8"
    )

    attempt_id = "2026-10-25T14:32:01Z-a1b2c3"
    record = {
        "attempt_id": attempt_id,
        "component_id": "comp-foo",
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "generation": {},
        "verification": _failing_v(),
    }
    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    attempts_dir.mkdir(parents=True)
    (attempts_dir / (attempt_id + ".json")).write_text(json.dumps(record), encoding="utf-8")


class _PageScan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = 0
        self.hrefs = []
        self.scripts = []  # list of [attrs dict, text]
        self._in_script = None

    def _note(self, tag, attrs):
        if tag == "form":
            self.forms += 1
        for name, value in attrs:
            if name == "href":
                self.hrefs.append(value)

    def handle_starttag(self, tag, attrs):
        self._note(tag, attrs)
        if tag == "script":
            entry = [dict(attrs), ""]
            self.scripts.append(entry)
            self._in_script = entry

    def handle_startendtag(self, tag, attrs):
        self._note(tag, attrs)
        if tag == "script":
            self.scripts.append([dict(attrs), ""])

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = None

    def handle_data(self, data):
        if self._in_script is not None:
            self._in_script[1] += data


def test_ac_ui_003(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    _build_repo(repo_root)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # Given: the snapshot holds a failing component with non-empty retry_feedback.
    nodes = {field(n, "id"): n for n in field(snapshot, "nodes")}
    assert field(nodes["comp-foo"], "status") == "failing"
    assert field(nodes["comp-foo"], "retry_feedback") == ["R-FOO-002"]

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    scan = _PageScan()
    scan.feed(html)
    scan.close()

    # No <form element.
    assert scan.forms == 0
    assert "<form" not in html.lower()

    # No href other than ones beginning with "#".
    for href in scan.hrefs:
        assert isinstance(href, str) and href.startswith("#"), href

    # Exactly two script elements.
    assert len(scan.scripts) == 2, [s[0] for s in scan.scripts]

    data_blocks = [s for s in scan.scripts if s[0].get("id") == "tracker-snapshot"]
    modules = [s for s in scan.scripts if s[0].get("type") == "module"]
    assert len(data_blocks) == 1
    assert len(modules) == 1
    assert data_blocks[0] is not modules[0]

    # The data block is JSON data, not script.
    assert data_blocks[0][0].get("type") != "module"
    json.loads(data_blocks[0][1])

    app_js = (
        Path(provenance_tracker_ui.__file__).parent / "static" / "app.js"
    ).read_text(encoding="utf-8")
    assert modules[0][1] == app_js + "\ninit(document);\n"