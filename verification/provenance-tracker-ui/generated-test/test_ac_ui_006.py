# hotdocs-criterion: sha256:0d392ccd4ef2d6e6af1ab5b370400c30a5610f53199b03f59b206ffad1218b0d
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_TRACKER_BODY = (
    "from pathlib import Path\n"
    "\n"
    "def _log(line):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
    "    _log('check_readiness')\n"
    "    verification_report = {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [\n"
    "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'},\n"
    "        ],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'mutation_score': None,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': None,\n"
    "        'mutation_mutants': None,\n"
    "        'mutation_killed': None,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "    license_scan = {'blocked': False}\n"
    "    secret_scan = {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@4.0.0',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "    pcr = {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': verification_report,\n"
    "        'license_scan': license_scan,\n"
    "        'secret_scan': secret_scan,\n"
    "        'environment_changes': [],\n"
    "    }\n"
    "    return {\n"
    "        'scope': 'whole-corpus' if changed_ids is None else 'blast-radius',\n"
    "        'ready': True,\n"
    "        'components': {'comp-foo': pcr},\n"
    "        'capabilities': {},\n"
    "        'secret_scan': None,\n"
    "        'not_ready_reasons': [],\n"
    "    }\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures ' + str(component_id))\n"
    "    return []\n"
    "\n"
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    raise RuntimeError('not used by this test')\n"
)


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker-calls.log"

    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    source = "LOG_PATH = " + repr(str(log_path)) + "\n" + FAKE_TRACKER_BODY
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
                "documents": {"component.md": "# Foo\n"},
            }
        },
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    }
    verification = repo_root / "verification"
    verification.mkdir()
    (verification / "corpus-graph.json").write_text(
        json.dumps(graph, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return repo_root, log_path


def test_ac_ui_006_rendered_page_needs_no_server(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    # The fake provenance-tracker really was the one consulted.
    assert log_path.is_file()
    assert log_path.read_text(encoding="utf-8").splitlines().count("check_readiness") == 1
    ids = [field(n, "id") for n in field(snapshot, "nodes")]
    assert ids == ["comp-foo"]

    index = out_dir / "index.html"
    assert index.is_file()
    html = index.read_text(encoding="utf-8")
    assert html.strip() != ""

    assert "fetch(" not in html
    assert "XMLHttpRequest" not in html
    assert "http://" not in html
    assert "https://" not in html


def test_ac_ui_006_module_exposes_no_serve_function():
    assert not hasattr(provenance_tracker_ui, "serve")
    for name in dir(provenance_tracker_ui):
        if name.startswith("_"):
            continue
        obj = getattr(provenance_tracker_ui, name)
        if callable(obj) and (name == "serve" or name.startswith("serve_")):
            raise AssertionError("module exposes a serve function: " + name)


def test_ac_ui_006_serve_subcommand_is_usage_error(tmp_path, monkeypatch, capsys):
    repo_root, _log_path = _build_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    code = provenance_tracker_ui.main(["track", "ui", "serve"])
    assert code == 2

    code = provenance_tracker_ui.main(
        ["track", "ui", "serve", "--repo-root=" + str(repo_root)]
    )
    assert code == 2

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "usage error:" in captured.err

    # A usage error starts nothing and writes no page.
    assert not (repo_root / ".hotdocs" / "ui" / "index.html").exists()
    assert not (tmp_path / ".hotdocs" / "ui" / "index.html").exists()