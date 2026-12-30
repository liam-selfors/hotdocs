# hotdocs-criterion: sha256:31d015501104522db98f395bef9ed90b5fbc1607fee5fe64aec8c599c5a1747b
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _v(component_id, overall):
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


def _hit(component_id, overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id, overall),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _build_repo(repo_root):
    report = {
        "scope": "whole-corpus",
        "ready": False,
        "components": {
            "comp-bar": _hit("comp-bar", "fail"),
            "comp-foo": _hit("comp-foo", "pass"),
        },
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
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

    graph = {
        "nodes": {
            "comp-foo": {"type": "component"},
            "comp-bar": {"type": "component"},
        },
        "edges": [],
        "aggregates": {},
    }
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(graph), encoding="utf-8"
    )


def _rgb(value):
    m = re.match(r"^rgba?\(([^)]*)\)$", value.strip())
    assert m, "not an rgb colour: " + repr(value)
    parts = [p.strip() for p in m.group(1).replace("/", ",").split(",")]
    return tuple(int(round(float(p))) for p in parts[:3])


def _luminance(rgb):
    channels = []
    for v in rgb:
        c = v / 255
        if c <= 0.04045:
            c = c / 12.92
        else:
            c = ((c + 0.055) / 1.055) ** 2.4
        channels.append(c)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la = _luminance(a)
    lb = _luminance(b)
    lighter = max(la, lb)
    darker = min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _check_opening(page):
    body_bg = page.find(css="body").style("background-color")
    body_rgb = _rgb(body_bg)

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

    for colour in (foo_color, bar_color):
        ratio = _contrast(_rgb(colour), body_rgb)
        assert ratio >= 3, (colour, body_bg, ratio)

    assert page.console_errors() == []
    return body_bg


def test_ac_ui_013(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)
    statuses = {field(n, "id"): field(n, "status") for n in field(snapshot, "nodes")}
    assert statuses.get("comp-foo") == "passing"
    assert statuses.get("comp-bar") == "failing"

    index = out_dir / "index.html"
    assert index.is_file()

    light_page = browser.open(index)
    light_bg = _check_opening(light_page)

    dark_page = browser.open(index, color_scheme="dark")
    dark_bg = _check_opening(dark_page)

    assert light_bg != dark_bg
    assert light_page.console_errors() == []
    assert dark_page.console_errors() == []