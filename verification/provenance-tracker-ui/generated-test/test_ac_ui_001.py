# hotdocs-criterion: sha256:ee3c163fc23abf48098531819356b939ab66f16ba0766b5a23bf3fc5fb87b399
import dataclasses
import json
import re
from pathlib import Path

import provenance_tracker_ui


SNAPSHOT_OPEN = '<script type="application/json" id="tracker-snapshot">'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _default(o):
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return dataclasses.asdict(o)
    if hasattr(o, "to_dict"):
        return o.to_dict()
    if isinstance(o, (set, tuple)):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    return o.__dict__


def to_plain(value):
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        value = dataclasses.asdict(value)
    return json.loads(json.dumps(value, default=_default))


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _secret_scan():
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


def _verify_report(not_ready_reasons):
    return {
        "scope": "whole-corpus",
        "ready": not not_ready_reasons,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": {
                    "gate_version": "license_scanner@1.0.0",
                    "blocked": False,
                    "findings": [],
                    "cache_hit": False,
                },
                "secret_scan": _secret_scan(),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": list(not_ready_reasons),
    }


def _corpus_graph():
    return {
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


def _build_repo(tmp_path, not_ready_reasons):
    repo_root = tmp_path / "repo"
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    log_path = tmp_path / "check_readiness.log"
    report_json = json.dumps(_verify_report(not_ready_reasons))
    source = (
        "import json\n"
        "\n"
        "_REPORT = " + repr(report_json) + "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return json.loads(_REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")
    verification = repo_root / "verification"
    verification.mkdir(parents=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(_corpus_graph(), sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return repo_root, log_path


def _snapshot_text(html):
    assert html.count(SNAPSHOT_OPEN) == 1
    start = html.index(SNAPSHOT_OPEN) + len(SNAPSHOT_OPEN)
    end = html.index("</script>", start)
    return html[start:end]


def _is_external(url):
    if url == "" or url.startswith("#"):
        return False
    if url.lower().startswith("data:"):
        return False
    return True


def test_ac_ui_001_self_contained_page(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, [])
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert log_path.read_text(encoding="utf-8").splitlines() == ["check_readiness"]

    entries = sorted(p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*"))
    assert entries == ["index.html"]
    index = out_dir / "index.html"
    assert index.is_file()
    html = index.read_text(encoding="utf-8")

    parsed = json.loads(_snapshot_text(html))
    assert parsed == to_plain(snapshot)

    app_js = (Path(provenance_tracker_ui.__file__).parent / "static" / "app.js").read_text(
        encoding="utf-8"
    )
    assert app_js in html
    outside = html.replace(app_js, "", 1)

    assert re.search(r'<[A-Za-z][^<>]*\sdata-node-id="comp-foo"', outside) is not None

    assert "fetch(" not in outside
    assert "XMLHttpRequest" not in outside
    assert "WebAssembly" not in outside

    for match in re.finditer(r'\s(src|href)\s*=\s*(["\']?)([^"\'\s>]*)\2', outside, re.IGNORECASE):
        url = match.group(3)
        assert not _is_external(url), "external reference: " + match.group(0)


def test_ac_ui_001_script_close_in_reason_is_escaped(tmp_path):
    reasons = ["comp-foo: weird reason </script><b>x</b> — run hotdocs generate comp-foo"]
    repo_root, log_path = _build_repo(tmp_path, reasons)
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    parsed = json.loads(_snapshot_text(html))
    plain = to_plain(snapshot)
    assert parsed == plain
    assert field(snapshot, "not_ready_reasons") == reasons or list(
        field(snapshot, "not_ready_reasons")
    ) == reasons