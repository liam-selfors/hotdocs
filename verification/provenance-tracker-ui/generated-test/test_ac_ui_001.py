# hotdocs-criterion: sha256:ee3c163fc23abf48098531819356b939ab66f16ba0766b5a23bf3fc5fb87b399
import dataclasses
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def to_plain(value):
    if isinstance(value, dict):
        plain = value
    elif hasattr(value, "to_dict"):
        plain = value.to_dict()
    elif dataclasses.is_dataclass(value):
        plain = dataclasses.asdict(value)
    else:
        plain = {
            name: field(value, name)
            for name in ("scope", "changed_ids", "ready", "not_ready_reasons", "nodes", "edges")
        }
    return json.loads(json.dumps(plain))


SNAPSHOT_RE = re.compile(
    r'<script type="application/json" id="tracker-snapshot">(.*?)</script>',
    re.DOTALL,
)


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:00",
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }


def secret_scan():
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


def make_report(ready, reasons):
    return {
        "scope": "whole-corpus",
        "ready": ready,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report(),
                "license_scan": {"blocked": False, "flagged": False, "matches": []},
                "secret_scan": secret_scan(),
            }
        },
        "capabilities": {},
        "secret_scan": secret_scan(),
        "not_ready_reasons": reasons,
    }


def corpus_graph():
    return {
        "nodes": {
            "comp-foo": {
                "type": "component",
                "verification": verification_report(),
                "provenance": {"component_id": "comp-foo"},
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {"component.md": "# comp-foo\n"},
            }
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


def build_repo(root, report, log_path):
    root.mkdir(parents=True, exist_ok=True)
    fake_dir = root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import json\n"
        "\n"
        "REPORT = json.loads(" + repr(json.dumps(report)) + ")\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('check_readiness\\n')\n"
        "    return json.loads(json.dumps(REPORT))\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('last_requirement_failures ' + str(component_id) + '\\n')\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")
    verification = root / "verification"
    verification.mkdir(parents=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(corpus_graph(), sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return root


def extract_snapshot(html):
    matches = SNAPSHOT_RE.findall(html)
    assert len(matches) == 1, "expected exactly one tracker-snapshot element"
    return json.loads(matches[0])


ATTR_RE = re.compile(r"""\s(src|href)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)


def test_ac_ui_001_self_contained_page(tmp_path):
    log_path = tmp_path / "calls.log"
    repo_root = build_repo(tmp_path / "repo", make_report(True, []), log_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    entries = sorted(p.name for p in out_dir.iterdir())
    assert entries == ["index.html"]
    assert (out_dir / "index.html").is_file()

    html = (out_dir / "index.html").read_text(encoding="utf-8")

    assert extract_snapshot(html) == to_plain(snapshot)

    assert re.search(r'<[A-Za-z][A-Za-z0-9-]*\s[^>]*data-node-id="comp-foo"', html)

    app_js_path = Path(provenance_tracker_ui.__file__).resolve().parent / "static" / "app.js"
    app_js = app_js_path.read_text(encoding="utf-8")
    assert app_js in html
    outside = html.replace(app_js, "", 1)

    assert "fetch(" not in outside
    assert "XMLHttpRequest" not in outside
    assert "WebAssembly" not in outside

    for match in ATTR_RE.finditer(outside):
        value = next(v for v in (match.group(3), match.group(4), match.group(5)) if v is not None)
        value = value.strip()
        assert value.startswith("#") or value.lower().startswith("data:"), (
            "external resource reference: " + match.group(0)
        )


def test_ac_ui_001_script_close_in_reason_is_escaped(tmp_path):
    log_path = tmp_path / "calls.log"
    reasons = ["comp-foo: odd </script><script>alert(1)</script> text"]
    repo_root = build_repo(tmp_path / "repo", make_report(False, reasons), log_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    parsed = extract_snapshot(html)
    plain = to_plain(snapshot)
    assert parsed == plain
    assert parsed["not_ready_reasons"] == reasons