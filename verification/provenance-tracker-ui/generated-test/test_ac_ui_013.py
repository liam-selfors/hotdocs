# hotdocs-criterion: sha256:0c6a7cb6f0d4f640b47981c78e669fe8708e02e3837f2c10568e55c91c00e7c6
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall, req_id, result):
    criteria = [
        {
            "id": "AC-" + req_id[2:],
            "covers": req_id,
            "kind": "compiled",
            "result": result,
        }
    ]
    if result == "fail":
        criteria[0]["failure_detail"] = {
            "message": "x equals 1 failed",
            "expected": 1,
            "actual": 2,
        }
        criteria[0]["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": {req_id: result},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "0" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": overall,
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


def _license_scan():
    return {
        "flagged": False,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _check_result(component_id, overall, req_id, result):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall, req_id, result),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
    }


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "fake_calls.log"
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-foo": _check_result("comp-foo", "pass", "R-FOO-001", "pass"),
            "comp-bar": _check_result("comp-bar", "fail", "R-BAR-001", "fail"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": ["comp-bar: verification failed"],
    }

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(report) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    return copy.deepcopy(_REPORT)\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + str(component_id))\n"
        "    if component_id == 'comp-bar':\n"
        "        return ['R-BAR-001']\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-bar": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {},
            },
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {},
            },
        },
        "edges": [{"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"}],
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


def _rgb(value):
    m = re.match(r"rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)", value)
    assert m, "not an rgb() colour: " + repr(value)
    return tuple(int(round(float(g))) for g in m.groups())


def _luminance(rgb):
    out = []
    for v in rgb:
        c = v / 255
        c = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        out.append(c)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def test_ac_ui_013_tone_borders_contrast_in_light_and_dark(tmp_path, browser):
    repo_root, log_path = _build_repo(tmp_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert calls.count("check_readiness") == 1

    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses == {"comp-bar": "failing", "comp-foo": "passing"}

    index = out_dir / "index.html"
    assert index.is_file()

    backgrounds = []
    for scheme in ("light", "dark"):
        page = browser.open(index, color_scheme=scheme)

        foo = page.find(css='li.node[data-node-id="comp-foo"]')
        bar = page.find(css='li.node[data-node-id="comp-bar"]')

        foo_classes = (foo.attribute("class") or "").split()
        bar_classes = (bar.attribute("class") or "").split()
        assert "tone-ok" in foo_classes, (scheme, foo_classes)
        assert "tone-fail" in bar_classes, (scheme, bar_classes)

        assert foo.style("border-left-width") == "4px", scheme
        assert bar.style("border-left-width") == "4px", scheme

        foo_color = foo.style("border-left-color")
        bar_color = bar.style("border-left-color")
        assert foo_color != bar_color, (scheme, foo_color, bar_color)

        body_bg = page.find(css="body").style("background-color")
        bg = _rgb(body_bg)
        for color in (foo_color, bar_color):
            ratio = _contrast(_rgb(color), bg)
            assert ratio >= 3, (scheme, color, body_bg, ratio)

        backgrounds.append(body_bg)
        assert page.console_errors() == [], scheme

    assert backgrounds[0] != backgrounds[1], backgrounds