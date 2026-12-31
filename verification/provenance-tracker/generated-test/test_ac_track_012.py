# hotdocs-criterion: sha256:921b8ad4ff914a8ccccbf55b7098921a4a47379feb63358448cf331bdc3d2c94
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


V = {
    "component_id": "comp-foo",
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
    "overall": "pass",
}

L = {
    "component_id": "comp-foo",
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

S = {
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

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": V,
    "license_scan": L,
    "secret_scan": S,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

NOT_SEALED = {
    "hit": False,
    "sealed": False,
    "reason": "not_sealed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}

IMPACT_REPORT = {
    "impacted": [{"component_id": "comp-foo", "reason": "direct", "via": None}],
    "precondition_error": None,
}


def _logger_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
    )


def _provenance_checker_source(log_path):
    return (
        _logger_source(log_path)
        + "HIT = " + repr(HIT) + "\n"
        + "NOT_SEALED = " + repr(NOT_SEALED) + "\n"
        + "class _Key:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = 'sha256:h'\n"
        + "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        + "        self.gate_versions = {'verifier': 'v@1'}\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "        self.indirect_code = {}\n"
        + "        self.testing_hash = 'sha256:e'\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log(['current_sealed_key', component_id])\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log(['current_provenance_key', component_id])\n"
        + "    return _Key()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log(['check_provenance', component_id, spec_bundle_hash])\n"
        + "    return dict(HIT)\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log(['check_sealed_provenance', component_id])\n"
        + "    return dict(NOT_SEALED)\n"
    )


def _impact_analyzer_source(log_path):
    return (
        _logger_source(log_path)
        + "REPORT = " + repr(IMPACT_REPORT) + "\n"
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        + "    _log(['compute_blast_radius', list(changed_ids)])\n"
        + "    return {'impacted': [dict(e) for e in REPORT['impacted']], 'precondition_error': None}\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "def scan(repo_root):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        + "        f.write(str(repo_root) + '\\n')\n"
        + "    return {'flagged': False, 'matches': []}\n"
    )


def test_ac_track_012_dict_shaped_dependency_results_read_correctly(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    checker_log = logs / "provenance_checker.log"
    impact_log = logs / "impact_analyzer.log"
    scan_log = logs / "secret_scanner.log"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(checker_log),
    )
    _write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        _impact_analyzer_source(impact_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(scan_log),
    )

    try:
        report = provenance_tracker.check_readiness(repo_root, ["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure this criterion guards
        pytest.fail("check_readiness raised AttributeError on dict-shaped results: " + repr(exc))

    # The dict-shaped impacted entry was read: comp-foo came from component_id.
    impact_calls = _read_log(impact_log)
    assert impact_calls == [["compute_blast_radius", ["comp-foo"]]]

    checker_calls = _read_log(checker_log)
    provenance_calls = [c for c in checker_calls if c[0] == "check_provenance"]
    assert provenance_calls, checker_calls
    assert all(c[1] == "comp-foo" for c in provenance_calls)
    assert all(c[2] == "sha256:h" for c in provenance_calls)

    assert field(report, "scope") == "blast-radius"

    components = field(report, "components")
    assert list(components.keys()) == ["comp-foo"]
    assert components["comp-foo"] == HIT

    # The dict-shaped hit (hit True, overall "pass") was read as a passing hit.
    assert field(report, "not_ready_reasons") == []
    assert field(report, "ready") is True
    assert field(report, "capabilities") == {}

    assert scan_log.read_text(encoding="utf-8").splitlines() == [str(repo_root)]