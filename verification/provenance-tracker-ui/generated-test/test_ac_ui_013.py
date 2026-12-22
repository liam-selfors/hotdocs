# hotdocs-criterion: sha256:0c6a7cb6f0d4f640b47981c78e669fe8708e02e3837f2c10568e55c91c00e7c6
import json
import re
from pathlib import Path

import provenance_tracker_ui


FAKE_TRACKER_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "def _verification_report(component_id, overall):\n"
    "    result = 'pass' if overall == 'pass' else 'fail'\n"
    "    rid = 'R-' + component_id.upper().replace('COMP-', '') + '-001'\n"
    "    aid = 'AC-' + component_id.upper().replace('COMP-', '') + '-001'\n"
    "    criterion = {'id': aid, 'covers': rid, 'kind': 'compiled', 'result': result}\n"
    "    if result == 'fail':\n"
    "        criterion['failure_detail'] = {'message': 'x failed', 'expected': 1, 'actual': 2}\n"
    "        criterion['failure_origin'] = 'implementation'\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [criterion],\n"
    "        'requirement_results': {rid: result},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.9,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 9,\n"
    "        'mutation_survivors': ['x.py:1: a < b -> a >= b'],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
    "\n"
    "def _secret_scan():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def _check(component_id, overall):\n"
    "    return {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': _verification_report(component_id, overall),\n"
    "        'license_scan': {'blocked': False, 'flagged': False, 'matches': []},\n"
    "        'secret_scan': _secret_scan(),\n"
    "        'environment_changes': [],\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    return {\n"
    "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
    "        'ready': False,\n"
    "        'components': {\n"
    "            'comp-bar': _check('comp-bar', 'fail'),\n"
    "            'comp-foo': _check('comp-foo', 'pass'),\n"
    "        },\n"
    "        'capabilities': {},\n"
    "        'secret_scan': _secret_scan(),\n"
    "        'not_ready_reasons': ['comp-bar: verification failed'],\n"
    "    }\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    if component_id == 'comp-bar':\n"
    "        return ['R-BAR-001']\n"
    "    return []\n"
    "\n"
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    raise NotImplementedError('not used by this test')\n"
)


def _component_node(slug):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "ok",
        "sealed": True,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {"component.md": "# " + slug + "\n"},
    }


def _build_repo(repo_root):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    (tracker_dir / "provenance_tracker.py").write_text(FAKE_TRACKER_SOURCE, encoding="utf-8")

    graph = {
        "nodes": {
            "comp-bar": _component_node("bar"),
            "comp-foo": _component_node("foo"),
        },
        "edges": [{"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"}],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.5,
            "orphan_var_rate": 0.0,
        },
    }
    verification = repo_root / "verification"
    verification.mkdir(parents=True)
    (verification / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def _rgb(value):
    m = re.match(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)", value.strip())
    assert m is not None, "not an rgb colour: " + repr(value)
    return tuple(float(m.group(i)) for i in (1, 2, 3))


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
    la = _luminance(_rgb(a))
    lb = _luminance(_rgb(b))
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
    assert _contrast(foo_color, bg) >= 3, (foo_color, bg)
    assert _contrast(bar_color, bg) >= 3, (bar_color, bg)

    assert page.console_errors() == []
    return bg


def test_ac_ui_013_tone_classes_and_contrast_in_light_and_dark(tmp_path, browser):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    out_dir = tmp_path / "out"

    provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)
    index = out_dir / "index.html"
    assert index.is_file()

    light_page = browser.open(index)
    light_bg = _check_opening(light_page)

    dark_page = browser.open(index, color_scheme="dark")
    dark_bg = _check_opening(dark_page)

    assert light_bg != dark_bg
    assert light_page.console_errors() == []
    assert dark_page.console_errors() == []