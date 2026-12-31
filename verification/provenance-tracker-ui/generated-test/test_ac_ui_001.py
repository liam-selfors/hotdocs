# hotdocs-criterion: sha256:d27fe80e25ce5c531b4b0dcd13cf26ca9f3157c71b11c73e7d9a7b443a748864
import copy
import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


SNAPSHOT_OPEN = '<script type="application/json" id="tracker-snapshot">'
SNAPSHOT_KEYS = ["scope", "changed_ids", "ready", "not_ready_reasons", "nodes", "edges"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id):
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


def _license_scan(component_id):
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


def _secret_scan():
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
        "verification_report": _verification_report(component_id),
        "license_scan": _license_scan(component_id),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _report(ready, not_ready_reasons):
    return {
        "scope": "whole-corpus",
        "ready": ready,
        "components": {"comp-foo": _hit("comp-foo")},
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": list(not_ready_reasons),
        "notes": [],
    }


def _build_repo(repo_root, report):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    report = copy.deepcopy(REPORT)\n"
        "    report['scope'] = 'blast-radius' if changed_ids is not None else 'whole-corpus'\n"
        "    return report\n"
        "\n"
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
    verification = repo_root / "verification"
    verification.mkdir(parents=True)
    (verification / "corpus-graph.json").write_text(json.dumps(graph), encoding="utf-8")


def _snapshot_as_plain(snapshot):
    if isinstance(snapshot, dict):
        plain = snapshot
    else:
        plain = {k: field(snapshot, k) for k in SNAPSHOT_KEYS}
    return json.loads(json.dumps(plain))


def _inlined_snapshot(html):
    assert html.count(SNAPSHOT_OPEN) == 1, "expected exactly one tracker-snapshot element"
    start = html.index(SNAPSHOT_OPEN) + len(SNAPSHOT_OPEN)
    end = html.index("</script>", start)
    return json.loads(html[start:end])


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lis = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        d = {}
        for name, value in attrs:
            d[name.lower()] = value
            if name.lower() in ("src", "href"):
                self.links.append((tag, name, value))
        if tag.lower() == "li":
            self.lis.append(d)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def _render(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root, report)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)
    return out_dir, snapshot


def test_ac_ui_001_single_self_contained_page(tmp_path):
    out_dir, snapshot = _render(tmp_path, _report(True, []))

    entries = sorted(out_dir.rglob("*"))
    assert entries == [out_dir / "index.html"]
    assert (out_dir / "index.html").is_file()

    html = (out_dir / "index.html").read_text(encoding="utf-8")

    assert _inlined_snapshot(html) == _snapshot_as_plain(snapshot)

    collector = _Collector()
    collector.feed(html)
    collector.close()
    matching = [
        li for li in collector.lis
        if li.get("data-node-id") == "comp-foo"
        and "node" in (li.get("class") or "").split()
    ]
    assert len(matching) == 1, "expected one node element for comp-foo"

    app_js_path = Path(provenance_tracker_ui.__file__).parent / "static" / "app.js"
    app_js = app_js_path.read_text(encoding="utf-8")
    assert app_js in html, "static/app.js must be inlined verbatim"
    outside = html.replace(app_js, "", 1)

    assert "fetch(" not in outside
    assert "XMLHttpRequest" not in outside
    assert "WebAssembly" not in outside

    outside_collector = _Collector()
    outside_collector.feed(outside)
    outside_collector.close()
    external = [
        (tag, name, value) for tag, name, value in outside_collector.links
        if not (value or "").startswith("#")
    ]
    assert external == []


def test_ac_ui_001_script_close_in_reasons_is_escaped(tmp_path):
    reason = "comp-foo: </script><script>alert(1)</script> not ready"
    out_dir, snapshot = _render(tmp_path, _report(False, [reason]))

    plain = _snapshot_as_plain(snapshot)
    assert reason in plain["not_ready_reasons"]

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert _inlined_snapshot(html) == plain