# hotdocs-criterion: sha256:ee3c163fc23abf48098531819356b939ab66f16ba0766b5a23bf3fc5fb87b399
import dataclasses
import json
import re
from pathlib import Path

import provenance_tracker_ui


SNAPSHOT_OPEN = '<script type="application/json" id="tracker-snapshot">'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def to_plain(value):
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(v) for v in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return to_plain(dataclasses.asdict(value))
    if hasattr(value, "to_dict") and callable(getattr(value, "to_dict")):
        return to_plain(value.to_dict())
    if hasattr(value, "__dict__") and not isinstance(value, (str, int, float, bool)):
        return to_plain(dict(vars(value)))
    return value


def _secret_scan_result():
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


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _verify_report(ready, reasons):
    return {
        "scope": "whole-corpus",
        "ready": ready,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": {
                    "gate_version": "license_scanner@1.0.0",
                    "blocked": False,
                    "findings": [],
                },
                "secret_scan": _secret_scan_result(),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": _secret_scan_result(),
        "not_ready_reasons": reasons,
    }


def _build_repo(tmp_path, ready, reasons):
    repo_root = tmp_path / "repo"
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    log_path = tmp_path / "fake_calls.log"
    report = _verify_report(ready, reasons)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('check_readiness\\n')\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('not used')\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('last_requirement_failures ' + component_id + '\\n')\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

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
    ver = repo_root / "verification"
    ver.mkdir(parents=True)
    (ver / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return repo_root, log_path


def _extract_snapshot_text(html):
    assert html.count(SNAPSHOT_OPEN) == 1
    start = html.index(SNAPSHOT_OPEN) + len(SNAPSHOT_OPEN)
    end = html.index("</script>", start)
    return html[start:end]


def _app_js_text():
    path = Path(provenance_tracker_ui.__file__).resolve().parent / "static" / "app.js"
    return path.read_text(encoding="utf-8")


ATTR_RE = re.compile(
    r"(?<![\w-])(src|href)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))",
    re.IGNORECASE,
)


def _external_refs(text):
    refs = []
    for m in ATTR_RE.finditer(text):
        value = next(g for g in (m.group(2), m.group(3), m.group(4)) if g is not None)
        v = value.strip()
        if v == "" or v.startswith("#") or v.lower().startswith("data:"):
            continue
        refs.append(m.group(0))
    return refs


def test_ac_ui_001_self_contained_page(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, True, [])
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    entries = list(out_dir.iterdir())
    assert [p.name for p in entries] == ["index.html"]
    assert entries[0].is_file()

    html = (out_dir / "index.html").read_text(encoding="utf-8")

    parsed = json.loads(_extract_snapshot_text(html))
    expected = json.loads(json.dumps(to_plain(snapshot)))
    assert parsed == expected
    node_ids = [field(n, "id") for n in field(snapshot, "nodes")]
    assert "comp-foo" in node_ids

    assert re.search(r"<[A-Za-z][A-Za-z0-9]*\b[^>]*\sdata-node-id=\"comp-foo\"", html)

    app_js = _app_js_text()
    assert app_js in html
    rest = html.replace(app_js, "", 1) if app_js else html
    assert "fetch(" not in rest
    assert "XMLHttpRequest" not in rest
    assert "WebAssembly" not in rest
    assert _external_refs(rest) == []


def test_ac_ui_001_script_close_in_reason_is_escaped(tmp_path):
    reasons = ["comp-foo: odd text </script><script>alert(1)</script> end"]
    repo_root, log_path = _build_repo(tmp_path, False, reasons)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    parsed = json.loads(_extract_snapshot_text(html))
    expected = json.loads(json.dumps(to_plain(snapshot)))
    assert parsed == expected
    assert list(field(snapshot, "not_ready_reasons")) == reasons
    assert parsed["not_ready_reasons"] == reasons