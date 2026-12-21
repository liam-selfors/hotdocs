# hotdocs-criterion: sha256:4bd356e569ac62f6f49f5237f767505b3c9f88ed74a6652fff4f5c2c54efd920
import copy
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PASSING_SEALED = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": "sha256:" + "0" * 64,
    "written_at": "2026-11-02T00:00:00Z",
}

MISSED_SEALED = {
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

PLAIN_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {
        "component_id": "comp-plain",
        "criteria": [
            {"id": "AC-PLAIN-001", "covers": "R-PLAIN-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-PLAIN-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["plain.py:1: a < b -> a >= b"],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "1" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    },
    "license_scan": {
        "component_id": "comp-plain",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.1,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    },
    "secret_scan": {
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
    },
    "environment_changes": [],
}

CLEAN_SCAN = {"flagged": False, "matches": []}
FLAGGED_SCAN = {
    "flagged": True,
    "matches": [{"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, cid, prefix, sealed):
    base = repo_root / "specs" / "components" / slug
    text = (
        "---\n"
        "id: " + cid + "\n"
        "title: " + slug + " fixture\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
    )
    if sealed:
        text += "sealed: true\nsource_path: legacy/" + slug + "/\n"
    text += "---\n\n# " + cid + "\n\nA fixture component.\n"
    _write(base / "component.md", text)
    rid = "R-" + prefix + "-001"
    aid = "AC-" + prefix + "-001"
    _write(
        base / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — MUST exist.\n",
    )
    _write(
        base / "acceptance" / (aid + ".md"),
        "# " + aid + "\n\nCovers: " + rid + "\nKind: llm-judge\n\nIt exists.\n",
    )


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    inv_log = logs / "invocations.log"
    gate_log = logs / "gate_runner.log"
    scan_log = logs / "scan.log"

    _component(repo_root, "seal", "comp-seal", "SEAL", True)
    _component(repo_root, "plain", "comp-plain", "PLAIN", False)

    checker = (
        "import copy\n"
        "import json\n"
        "\n"
        "LOG = " + repr(str(inv_log)) + "\n"
        "SEALED_RESULT = " + repr(sealed_result) + "\n"
        "PLAIN_RESULT = " + repr(PLAIN_HIT) + "\n"
        "\n"
        "def _log(name, *args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'name': name, 'args': list(args)}, default=str) + '\\n')\n"
        "\n"
        "class SealedKey:\n"
        "    def __init__(self, owners, source_path, source_hash, verifier_version):\n"
        "        self.owners = owners\n"
        "        self.source_path = source_path\n"
        "        self.source_hash = source_hash\n"
        "        self.verifier_version = verifier_version\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
        "        self.spec_bundle_hash = spec_bundle_hash\n"
        "        self.spec_bundle_parts = spec_bundle_parts\n"
        "        self.gate_versions = gate_versions\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    if component_id == 'comp-seal':\n"
        "        return SealedKey(['pipeline-team'], 'legacy/seal/', " + repr("sha256:" + "0" * 64) + ", 'verifier-orchestrator@2.0.0')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return ProvenanceKey(\n"
        "        " + repr("sha256:" + "a" * 64) + ",\n"
        "        {'spec': " + repr("sha256:" + "b" * 64) + ", 'dependency_code': " + repr("sha256:" + "c" * 64) + "},\n"
        "        {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "         'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "         'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'},\n"
        "        [{'kind': 'python', 'path': '.', 'definition_sha256': None, 'adapter_sha256': " + repr("sha256:" + "d" * 64) + ",\n"
        "          'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
        "        [],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root)\n"
        "    return copy.deepcopy(PLAIN_RESULT)\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return copy.deepcopy(SEALED_RESULT)\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker)

    gate_runner = (
        "with open(" + repr(str(gate_log)) + ", 'a', encoding='utf-8') as _f:\n"
        "    _f.write('loaded\\n')\n"
        "\n"
        "def run_gates(*args, **kwargs):\n"
        "    with open(" + repr(str(gate_log)) + ", 'a', encoding='utf-8') as _f:\n"
        "        _f.write('called\\n')\n"
        "    raise RuntimeError('component-gate-runner must never be called')\n"
    )
    _write(repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py", gate_runner)

    scanner = (
        "def scan(repo_root):\n"
        "    with open(" + repr(str(scan_log)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return " + repr(scan_result) + "\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner)

    return repo_root, inv_log, gate_log


def _calls(inv_log):
    if not inv_log.exists():
        return []
    return [json.loads(line) for line in inv_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _ids_for(calls, name):
    return {c["args"][0] for c in calls if c["name"] == name}


def test_sealed_hit_routes_through_sealed_check_only(tmp_path):
    repo_root, inv_log, gate_log = _build(tmp_path, PASSING_SEALED, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True, field(report, "not_ready_reasons")
    calls = _calls(inv_log)
    assert _ids_for(calls, "check_sealed_provenance") == {"comp-seal"}
    assert _ids_for(calls, "check_provenance") == {"comp-plain"}
    assert _ids_for(calls, "current_provenance_key") == {"comp-plain"}
    components = field(report, "components")
    assert components["comp-seal"] == PASSING_SEALED
    assert not gate_log.exists(), "component-gate-runner was loaded"


def test_sealed_miss_reports_sealed_reason(tmp_path):
    repo_root, inv_log, gate_log = _build(tmp_path, MISSED_SEALED, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_entries = [r for r in reasons if "comp-seal" in r]
    assert seal_entries == [
        "comp-seal: sealed provenance source_changed \u2014 run hotdocs generate comp-seal"
    ], reasons
    assert not gate_log.exists(), "component-gate-runner was loaded"


def test_flagged_repository_scan_never_blames_sealed_component(tmp_path):
    repo_root, inv_log, gate_log = _build(tmp_path, PASSING_SEALED, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(report, "not_ready_reasons"))
    assert not [r for r in reasons if "comp-seal" in r], reasons
    assert field(report, "components")["comp-seal"] == PASSING_SEALED
    assert not gate_log.exists(), "component-gate-runner was loaded"