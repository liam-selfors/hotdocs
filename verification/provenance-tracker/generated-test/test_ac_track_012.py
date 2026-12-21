# hotdocs-criterion: sha256:ec2ba60d6bbf9fa082934627ae488446a715b38c008b2e2dbbe74627225ddd75
"""AC-TRACK-012 (R-TRACK-012): check_readiness reads dict-shaped dependency
results (provenance-checker's ProvenanceCheckResult / SealedCheckResult,
impact-analyzer's BlastRadiusReport and its impacted entries) correctly and
never raises AttributeError on them."""

from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [
        {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": "sha256:" + "b" * 64,
            "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }
    ],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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

STORED_SECRET_SCAN = {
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

HIT_RESULT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": STORED_SECRET_SCAN,
    "environment_changes": [],
}

MISS_RESULT = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

SEALED_MISS = {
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

PROVENANCE_KEY = {
    "spec_bundle_hash": "sha256:" + "a" * 64,
    "spec_bundle_parts": {"spec": "sha256:" + "c" * 64, "dependency_code": "sha256:" + "d" * 64},
    "gate_versions": GATE_VERSIONS,
    "assets": [
        {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": "sha256:" + "b" * 64,
            "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }
    ],
    "drivers": [],
}

BLAST_RADIUS = {
    "impacted": [
        {"component_id": "comp-foo", "reason": "direct", "via": None},
    ],
    "precondition_error": None,
}


def build_repo(tmp_path, check_result):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "calls.log"

    write(
        repo / "specs" / "components" / "foo" / "component.md",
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
    write(
        repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do foo.\n",
    )
    write(
        repo / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n",
    )

    log_helper = (
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
    )

    checker_src = (
        log_helper
        + "CHECK_RESULT = " + repr(check_result) + "\n"
        + "SEALED_MISS = " + repr(SEALED_MISS) + "\n"
        + "KEY = " + repr(PROVENANCE_KEY) + "\n"
        + "\n"
        "class _ProvenanceKey:\n"
        "    def __init__(self, d):\n"
        "        self.spec_bundle_hash = d['spec_bundle_hash']\n"
        "        self.spec_bundle_parts = dict(d['spec_bundle_parts'])\n"
        "        self.gate_versions = dict(d['gate_versions'])\n"
        "        self.assets = [dict(a) for a in d['assets']]\n"
        "        self.drivers = [dict(x) for x in d['drivers']]\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _ProvenanceKey(KEY)\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    import copy\n"
        "    return copy.deepcopy(CHECK_RESULT)\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return dict(SEALED_MISS)\n"
    )
    write(repo / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    impact_src = (
        log_helper
        + "REPORT = " + repr(BLAST_RADIUS) + "\n"
        + "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log('compute_blast_radius ' + ','.join(changed_ids))\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
    )
    write(repo / "gen" / "impact-analyzer" / "impact_analyzer.py", impact_src)

    capability_src = (
        log_helper
        + "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "def _hit(capability_id):\n"
        "    return {'hit': True, 'capability_scenario_report': "
        "{capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios')\n"
        "    return {}\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance ' + str(capability_id))\n"
        "    return _hit(capability_id)\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('run_capability_gates ' + str(capability_id))\n"
        "    return _hit(capability_id)\n"
    )
    write(
        repo / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        capability_src,
    )

    scanner_src = (
        log_helper
        + "def scan(repo_root):\n"
        "    _log('scan ' + str(repo_root))\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return repo, log


def run_check(repo):
    try:
        return provenance_tracker.check_readiness(repo, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure under test
        pytest.fail("check_readiness raised AttributeError on dict-shaped results: " + repr(exc))


def read_log(log):
    return log.read_text().splitlines() if log.exists() else []


def test_dict_shaped_hit_is_read_as_ready(tmp_path):
    repo, log = build_repo(tmp_path, HIT_RESULT)

    report = run_check(repo)

    lines = read_log(log)
    assert any(line == "check_provenance comp-foo" for line in lines), lines
    assert any(line == "scan " + str(repo) for line in lines), lines

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert "comp-foo" in components
    assert field(components["comp-foo"], "hit") is True
    assert field(report, "not_ready_reasons") == []
    assert field(report, "ready") is True


def test_dict_shaped_miss_is_read_as_not_ready(tmp_path):
    repo, log = build_repo(tmp_path, MISS_RESULT)

    report = run_check(repo)

    lines = read_log(log)
    assert any(line == "check_provenance comp-foo" for line in lines), lines

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert "comp-foo" in components
    assert field(components["comp-foo"], "hit") is False
    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    assert any("comp-foo" in r for r in reasons), reasons