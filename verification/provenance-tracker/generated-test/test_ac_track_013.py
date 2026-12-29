# hotdocs-criterion: sha256:1587bec1b0d794572e5ac8e1a834375e6c8b90de56b0bfe847bbf6f84dea0ad4
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def entry(mapping, key):
    return mapping[key] if isinstance(mapping, dict) else getattr(mapping, key)


SEALED_HIT = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": "sha256:k",
    "written_at": "2026-11-02T00:00:00Z",
}

SEALED_MISS = {
    "hit": False,
    "sealed": True,
    "reason": "source_changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}

CLEAN_SCAN = {"flagged": False, "matches": []}

FLAGGED_SCAN = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _hit_for(component_id):
    v = {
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
        "overall": "pass",
    }
    l = {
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
    s = {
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
    return {
        "hit": True,
        "reason": None,
        "verification_report": v,
        "license_scan": l,
        "secret_scan": s,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    outside = tmp_path / "outside"
    outside.mkdir(parents=True)
    checker_log = outside / "checker.log"
    scan_log = outside / "scan.log"
    gate_runner_marker = outside / "gate_runner.log"

    _write(
        repo_root / "specs" / "components" / "seal" / "component.md",
        "---\n"
        "id: comp-seal\n"
        "title: Seal\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: pipeline/seal/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Seal\n",
    )
    _write(
        repo_root / "specs" / "components" / "plain" / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Plain\n",
    )

    checker_src = (
        "import json\n"
        "\n"
        "_LOG = " + repr(str(checker_log)) + "\n"
        "_SEALED_RESULT = " + repr(sealed_result) + "\n"
        "_PLAIN_HIT = " + repr(_hit_for("comp-plain")) + "\n"
        "\n"
        "def _log(name, args):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([name, [str(a) for a in args]]) + '\\n')\n"
        "\n"
        "class _SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'pipeline/seal/'\n"
        "        self.source_hash = 'sha256:k'\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id, repo_root])\n"
        "    if component_id == 'comp-seal':\n"
        "        return _SealedKey()\n"
        "    return None\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id, repo_root])\n"
        "    return dict(_SEALED_RESULT)\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id, repo_root])\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts])\n"
        "    result = json.loads(json.dumps(_PLAIN_HIT))\n"
        "    result['verification_report']['component_id'] = component_id\n"
        "    result['license_scan']['component_id'] = component_id\n"
        "    return result\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    scanner_src = (
        "_LOG = " + repr(str(scan_log)) + "\n"
        "_RESULT = " + repr(scan_result) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': _RESULT['flagged'], 'matches': [dict(m) for m in _RESULT['matches']]}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    assembler_src = (
        "def criterion_headers(component_id, repo_root):\n"
        "    return {}\n"
    )
    _write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_src)

    gate_runner_src = (
        "with open(" + repr(str(gate_runner_marker)) + ", 'a', encoding='utf-8') as _fh:\n"
        "    _fh.write('loaded\\n')\n"
    )
    _write(
        repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py",
        gate_runner_src,
    )

    return repo_root, checker_log, gate_runner_marker


def _calls(checker_log):
    if not checker_log.exists():
        return []
    out = []
    for line in checker_log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _ids_for(calls, name):
    return [args[0] for (n, args) in calls if n == name]


def test_sealed_and_plain_both_hit_is_ready(tmp_path):
    repo_root, checker_log, marker = _build(tmp_path, SEALED_HIT, CLEAN_SCAN)

    result = provenance_tracker.check_readiness(repo_root)

    assert field(result, "ready") is True

    calls = _calls(checker_log)
    sealed_ids = _ids_for(calls, "check_sealed_provenance")
    assert sealed_ids and set(sealed_ids) == {"comp-seal"}
    check_ids = _ids_for(calls, "check_provenance")
    assert check_ids and set(check_ids) == {"comp-plain"}
    key_ids = _ids_for(calls, "current_provenance_key")
    assert key_ids and set(key_ids) == {"comp-plain"}

    components = field(result, "components")
    assert entry(components, "comp-seal") == SEALED_HIT

    assert not marker.exists()


def test_sealed_miss_reports_exact_reason(tmp_path):
    repo_root, checker_log, marker = _build(tmp_path, SEALED_MISS, CLEAN_SCAN)

    result = provenance_tracker.check_readiness(repo_root)

    assert field(result, "ready") is False
    reasons = list(field(result, "not_ready_reasons"))
    seal_entries = [r for r in reasons if "comp-seal" in r]
    assert seal_entries == [
        "comp-seal: sealed provenance source_changed \u2014 run hotdocs generate comp-seal"
    ]
    assert not marker.exists()


def test_sealed_component_readiness_ignores_secret_scan(tmp_path):
    repo_root, checker_log, marker = _build(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    result = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(result, "not_ready_reasons"))
    assert not any("comp-seal" in r for r in reasons)
    assert not marker.exists()