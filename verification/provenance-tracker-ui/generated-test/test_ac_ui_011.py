# hotdocs-criterion: sha256:38147a42181a159acf58edccd61860f7bc02092ec5df2a7f0b0d99f915d154f5
import json
from html.parser import HTMLParser
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _ScriptCounter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            self.scripts.append(dict(attrs))

    def handle_startendtag(self, tag, attrs):
        if tag.lower() == "script":
            self.scripts.append(dict(attrs))


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "pass",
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


def _write_fake_tracker(repo_root, log_path):
    report = {
        "scope": "whole-corpus",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": {"blocked": False, "matches": [], "cache_hit": False},
                "secret_scan": _secret_scan(),
            }
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
    }
    src = (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = json.loads(" + repr(json.dumps(report)) + ")\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('check_readiness\\n')\n"
        "    return json.loads(json.dumps(REPORT))\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('last_requirement_failures ' + component_id + '\\n')\n"
        "    return []\n"
    )
    d = repo_root / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": True,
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
    v = repo_root / "verification"
    v.mkdir(parents=True, exist_ok=True)
    (v / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def test_ac_ui_011_app_js_inlined_once_as_module_script(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    log_path = tmp_path / "fake_tracker.log"

    _write_fake_tracker(repo_root, log_path)
    _write_corpus_graph(repo_root)

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # The fake ran.
    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1
    nodes = field(snapshot, "nodes")
    assert [field(n, "id") for n in nodes] == ["comp-foo"]

    html = (out_dir / "index.html").read_text(encoding="utf-8")

    asset_path = Path(provenance_tracker_ui.__file__).parent / "static" / "app.js"
    with open(asset_path, encoding="utf-8", newline="") as f:
        a_text = f.read()

    # Script element counts.
    parser = _ScriptCounter()
    parser.feed(html)
    parser.close()
    scripts = parser.scripts
    assert len(scripts) == 2, scripts
    modules = [s for s in scripts if s.get("type") == "module"]
    assert len(modules) == 1, scripts
    others = [s for s in scripts if s.get("type") != "module"]
    assert len(others) == 1
    assert others[0].get("type") == "application/json"
    assert others[0].get("id") == "tracker-snapshot"

    opening = '<script type="module">'
    assert html.count(opening) == 1
    assert html.lower().count("<script") == 2

    # The module element's text is exactly A + "\ninit(document);\n".
    start = html.index(opening) + len(opening)
    end = html.index("</script", start)
    module_text = html[start:end]
    assert module_text == a_text + "\ninit(document);\n"
    assert html[end:end + len("</script>")] == "</script>"

    # A occurs in index.html exactly once.
    assert html.count(a_text) == 1