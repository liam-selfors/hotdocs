# hotdocs-criterion: sha256:0b177c25844f73e3336347611071cd9ffc7f33b8191118fa020872e5107e188c
"""AC-TRACK-012: check_readiness reads dict-shaped dependency results.

Given a dict-shaped (never object-shaped) fake provenance-checker result and
a dict-shaped fake impact-analyzer impacted entry, check_readiness reads
hit/component_id/etc. correctly and does not raise AttributeError.
"""

from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


PASSING_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {"overall": "pass", "requirement_results": {}},
    "license_scan": {"blocked": False},
    "secret_scan": None,
    "environment_changes": [],
}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}


def _write_provenance_checker(repo_root, log_path, check_result):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(check_result) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "0" * 64) + "\n"
        "        self.spec_bundle_parts = " + repr({
            "spec": "sha256:" + "1" * 64,
            "dependency_code": "sha256:" + "2" * 64,
        }) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = " + repr([{
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": "sha256:" + "3" * 64,
            "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }]) + "\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return dict(RESULT)\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None,\n"
        "        'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "        'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_impact_analyzer(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('compute_blast_radius ' + ','.join(changed_ids) + '\\n')\n"
        "    return {\n"
        "        'impacted': [{'component_id': 'comp-foo', 'reason': 'direct', 'via': None}],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def _write_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def _setup(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    repo_root.mkdir()
    _write_corpus(repo_root)
    checker_log = logs / "checker.log"
    impact_log = logs / "impact.log"
    scan_log = logs / "scan.log"
    _write_provenance_checker(repo_root, checker_log, check_result)
    _write_impact_analyzer(repo_root, impact_log)
    _write_secret_scanner(repo_root, scan_log)
    return repo_root, checker_log, impact_log, scan_log


def _run(repo_root):
    try:
        return provenance_tracker.check_readiness(repo_root, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure being guarded
        pytest.fail("check_readiness raised AttributeError on dict-shaped results: " + repr(exc))


def test_dict_shaped_hit_and_impacted_entry_read_correctly(tmp_path):
    repo_root, checker_log, impact_log, scan_log = _setup(tmp_path, PASSING_HIT)

    report = _run(repo_root)

    # The dict-shaped impacted entry's component_id was read: comp-foo was checked.
    assert impact_log.is_file()
    assert "compute_blast_radius comp-foo" in impact_log.read_text(encoding="utf-8")
    checker_lines = checker_log.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in checker_lines

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert "comp-foo" in components
    entry = components["comp-foo"]
    assert field(entry, "hit") is True
    assert field(entry, "reason") is None

    # The dict-shaped hit was read as a hit: ready, with no reasons.
    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []


def test_dict_shaped_miss_is_read_as_a_miss(tmp_path):
    repo_root, checker_log, impact_log, scan_log = _setup(tmp_path, MISS)

    report = _run(repo_root)

    checker_lines = checker_log.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in checker_lines

    components = field(report, "components")
    assert "comp-foo" in components
    assert field(components["comp-foo"], "hit") is False

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    assert any("comp-foo" in r for r in reasons)