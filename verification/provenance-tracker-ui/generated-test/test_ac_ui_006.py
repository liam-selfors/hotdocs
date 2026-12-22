# hotdocs-criterion: sha256:0d392ccd4ef2d6e6af1ab5b370400c30a5610f53199b03f59b206ffad1218b0d
"""AC-UI-006: the rendered index.html needs no server of any kind.

Given a rendered index.html
When it is inspected for anything requiring a server
Then it contains no "fetch(", no "XMLHttpRequest", no "http://", and
  no "https://", and the module exposes no serve function and main
  treats a "serve" subcommand as a usage error returning 2
"""

import inspect
import json
from pathlib import Path

import provenance_tracker_ui


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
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

SECRET_SCAN = {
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

LICENSE_SCAN = {
    "scope": "full",
    "gate_version": "license_scanner@1.0.0",
    "blocked": False,
    "findings": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

PROVENANCE_CHECK_RESULT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "environment_changes": [],
}

CORPUS_GRAPH = {
    "nodes": {
        "comp-foo": {
            "type": "component",
            "verification": VERIFICATION_REPORT,
            "provenance": {"component_id": "comp-foo"},
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": "# Foo\n"},
        },
    },
    "edges": [],
    "aggregates": {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    },
}


def _write_fake_tracker(repo_root, log_path):
    src = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "COMPONENT = " + repr(PROVENANCE_CHECK_RESULT) + "\n"
        "SECRET_SCAN = " + repr(SECRET_SCAN) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {\n"
        "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
        "        'ready': True,\n"
        "        'components': {'comp-foo': COMPONENT},\n"
        "        'capabilities': {},\n"
        "        'secret_scan': SECRET_SCAN,\n"
        "        'not_ready_reasons': [],\n"
        "    }\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('not used')\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + component_id)\n"
        "    return []\n"
    )
    d = Path(repo_root) / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker-calls.log"
    _write_fake_tracker(repo_root, log_path)
    ver = repo_root / "verification"
    ver.mkdir(parents=True, exist_ok=True)
    (ver / "corpus-graph.json").write_text(
        json.dumps(CORPUS_GRAPH, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return repo_root, log_path


def test_rendered_page_requires_no_server(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)
    out_dir = tmp_path / "out"

    snapshot = provenance_tracker_ui.render_tracker_ui(out_dir, repo_root)

    assert log_path.read_text(encoding="utf-8").splitlines().count("check_readiness") == 1
    node_ids = [field(n, "id") if not isinstance(n, dict) else n["id"] for n in field(snapshot, "nodes")]
    assert node_ids == ["comp-foo"]

    index = out_dir / "index.html"
    assert index.is_file()
    html = index.read_text(encoding="utf-8")
    assert "comp-foo" in html

    assert "fetch(" not in html
    assert "XMLHttpRequest" not in html
    assert "http://" not in html
    assert "https://" not in html


def test_cli_build_page_requires_no_server(tmp_path, capsys):
    repo_root, _ = _build_repo(tmp_path)
    out_dir = tmp_path / "cli-out"

    code = provenance_tracker_ui.main(
        ["track", "ui", "build", "--repo-root", str(repo_root), "--out", str(out_dir)]
    )
    assert code == 0
    html = (out_dir / "index.html").read_text(encoding="utf-8")
    for forbidden in ("fetch(", "XMLHttpRequest", "http://", "https://"):
        assert forbidden not in html, forbidden


def test_module_exposes_no_serve_function():
    assert not hasattr(provenance_tracker_ui, "serve")
    serve_functions = [
        name
        for name, value in vars(provenance_tracker_ui).items()
        if not name.startswith("_")
        and "serve" in name.lower()
        and (inspect.isfunction(value) or inspect.isbuiltin(value))
    ]
    assert serve_functions == []


def test_serve_subcommand_is_usage_error(tmp_path, capsys):
    repo_root, _ = _build_repo(tmp_path)

    code = provenance_tracker_ui.main(["track", "ui", "serve"])
    assert code == 2
    captured = capsys.readouterr()
    assert "usage error:" in captured.err
    assert captured.out == ""

    code = provenance_tracker_ui.main(
        ["track", "ui", "serve", "--repo-root", str(repo_root)]
    )
    assert code == 2
    captured = capsys.readouterr()
    assert "usage error:" in captured.err
    assert captured.out == ""
    assert not (repo_root / ".hotdocs" / "ui" / "index.html").exists()