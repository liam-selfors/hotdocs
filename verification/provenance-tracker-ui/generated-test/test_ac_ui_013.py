# hotdocs-criterion: sha256:0c6a7cb6f0d4f640b47981c78e669fe8708e02e3837f2c10568e55c91c00e7c6
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id, overall):
    req = "R-" + component_id.upper().replace("COMP-", "") + "-001"
    result = "pass" if overall == "pass" else "fail"
    criterion = {
        "id": "AC-" + component_id.upper().replace("COMP-", "") + "-001",
        "covers": req,
        "kind": "compiled",
        "result": result,
    }
    if result == "fail":
        criterion["failure_detail"] = {"message": "x failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "criteria": [criterion],
        "requirement_results": {req: result},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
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


def _license_scan():
    return {
        "gate_version": "license_scanner@1.0.0",
        "blocked": False,
        "matches": [],
        "cache_hit": False,
    }


def _check_result(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, overall),
        "license_scan": _license_scan(),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
    }


def _verify_report():
    return {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-bar": _check_result("comp-bar", "fail"),
            "comp-foo": _check_result("comp-foo", "pass"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": ["comp-bar: verification failed"],
    }


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "ok",
        "sealed": True,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_repo(repo_root, log_path):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = (
        "from pathlib import Path\n"
        "\n"
        "_LOG = Path(" + repr(str(log_path)) + ")\n"
        "_REPORT = " + repr(_verify_report()) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return _REPORT\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('not used')\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + component_id)\n"
        "    return []\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-bar": _component_node(),
            "comp-foo": _component_node(),
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    }
    ver = repo_root / "verification"
    ver.mkdir(parents=True)
    (ver / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def _parse_rgb(value):
    m = re.match(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", value.strip())
    assert m is not None, "not an rgb colour: " + repr(value)
    return tuple(int(g) for g in m.groups())


def _channel(v):
    c = v / 255
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb):
    r, g, b = (_channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la = _luminance(a)
    lb = _luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _check_opening(page):
    foo = page.find(css='li.node[data-node-id="comp-foo"]')
    bar = page.find(css='li.node[data-node-id="comp-bar"]')

    foo_classes = (foo.attribute("class") or "").split()
    bar_classes = (bar.attribute("class") or "").split()
    assert "tone-ok" in foo_classes, foo_classes
    assert "tone-fail" in bar_classes, bar_classes

    assert foo.style("border-left-width") == "4px"
    assert bar.style("border-left-width") == "4px"

    foo_color = foo.style("border-left-color")
    bar_color = bar.style("border-left-color")
    assert foo_color != bar_color

    bg = page.find(css="body").style("background-color")
    bg_rgb = _parse_rgb(bg)
    assert _contrast(_parse_rgb(foo_color), bg_rgb) >= 3, (foo_color, bg)
    assert _contrast(_parse_rgb(bar_color), bg_rgb) >= 3, (bar_color, bg)

    assert page.console_errors() == []
    return bg


def test_ac_ui_013_tone_classes_and_contrast_in_light_and_dark(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake-calls.log"
    _build_repo(repo_root, log_path)

    out_dir = tmp_path / "out"
    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses.get("comp-foo") == "passing"
    assert statuses.get("comp-bar") == "failing"
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()

    index = out_dir / "index.html"
    assert index.is_file()

    light = browser.open(index)
    light_bg = _check_opening(light)

    dark = browser.open(index, color_scheme="dark")
    dark_bg = _check_opening(dark)

    assert light_bg != dark_bg