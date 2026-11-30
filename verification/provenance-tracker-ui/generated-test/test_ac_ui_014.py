# hotdocs-criterion: sha256:6922538b4b1f88e433d533e0f2dd272bc72d178851b0aeeb8e26cb965492943c
import json
import re
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _secret_scan_src():
    return (
        "{"
        "'scope': 'full', "
        "'gate_version': 'secret_scanner@3.1.0+detect-secrets.1.5.0', "
        "'flagged': False, "
        "'matches': [], "
        "'allowed': [], "
        "'unused_allowlist_entries': [], "
        "'notified': False, "
        "'notification_delivery_error': None, "
        "'cache_hit': False"
        "}"
    )


def _verification_report_src(component_id, overall, req_id, req_result):
    return (
        "{"
        "'component_id': " + repr(component_id) + ", "
        "'criteria': [{'id': " + repr("AC-" + req_id[2:]) + ", 'covers': " + repr(req_id)
        + ", 'kind': 'compiled', 'result': " + repr(req_result) + "}], "
        "'requirement_results': {" + repr(req_id) + ": " + repr(req_result) + "}, "
        "'interface_drift': False, "
        "'mutation_score': 0.9, "
        "'mutation_error': None, "
        "'assets': [], "
        "'drivers': [], "
        "'overall': " + repr(overall)
        + "}"
    )


def _provenance_check_src(component_id, overall, req_id, req_result):
    return (
        "{"
        "'hit': True, "
        "'reason': None, "
        "'verification_report': " + _verification_report_src(component_id, overall, req_id, req_result) + ", "
        "'license_scan': {'blocked': False}, "
        "'secret_scan': " + _secret_scan_src()
        + "}"
    )


def _write_fake_tracker(repo_root, log_path):
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    src = (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': False,\n"
        "        'components': {\n"
        "            'comp-foo': " + _provenance_check_src("comp-foo", "pass", "R-FOO-001", "pass") + ",\n"
        "            'comp-bar': " + _provenance_check_src("comp-bar", "fail", "R-BAR-001", "fail") + ",\n"
        "        },\n"
        "        'capabilities': {},\n"
        "        'secret_scan': " + _secret_scan_src() + ",\n"
        "        'not_ready_reasons': [" + repr("comp-bar: verification failed") + "],\n"
        "    }\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + component_id)\n"
        "    if component_id == 'comp-bar':\n"
        "        return ['R-BAR-001']\n"
        "    return []\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('not used by this test')\n"
    )
    (fake_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")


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


def _write_corpus_graph(repo_root):
    graph = {
        "nodes": {
            "comp-bar": _component_node(),
            "comp-foo": _component_node(),
        },
        "edges": [
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }
    vdir = repo_root / "verification"
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def test_ac_ui_014_single_inline_style_in_head(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    out_dir = tmp_path / "out"
    log_path = tmp_path / "fake.log"

    _write_fake_tracker(repo_root, log_path)
    _write_corpus_graph(repo_root)

    provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # The fake ran.
    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert log_lines.count("check_readiness") == 1

    text = (out_dir / "index.html").read_text(encoding="utf-8")

    # "<style" occurs exactly once.
    assert text.count("<style") == 1

    head_open = re.search(r"<head\b", text)
    assert head_open is not None, "no <head element"
    head_close = text.find("</head>")
    assert head_close != -1, "no </head>"
    style_pos = text.find("<style")
    assert head_open.start() < style_pos < head_close

    # The style element's text.
    style_end = text.find("</style>", style_pos)
    assert style_end != -1
    assert style_end < head_close
    style_open_end = text.find(">", style_pos)
    assert style_open_end != -1 and style_open_end < style_end
    style_text = text[style_open_end + 1:style_end]
    assert ".tone-fail" in style_text
    assert "--color-bg" in style_text

    # No inline style attributes and no <link elements.
    assert " style=" not in text
    assert "<link" not in text