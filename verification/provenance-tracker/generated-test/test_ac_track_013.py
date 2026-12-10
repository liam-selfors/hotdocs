# hotdocs-criterion: sha256:73accc530dff51a02f071926824cd35c49a923813f85263dce232afb445a8a2c
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_HIT = {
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


def _component_md(component_id, title, sealed):
    lines = [
        "---",
        "id: " + component_id,
        "title: " + title,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/seal/")
    else:
        lines.append("sealed: false")
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def _provenance_checker_source(log_path, sealed_result):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SEALED_RESULT = " + repr(sealed_result) + "\n"
        "\n"
        "\n"
        "def _log(name, *args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([name] + list(args), default=str, sort_keys=True) + '\\n')\n"
        "\n"
        "\n"
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self.__dict__[key]\n"
        "\n"
        "\n"
        "SPEC_HASH = 'sha256:' + 'a' * 64\n"
        "GATE_VERSIONS = {\n"
        "    'compiler': 'criterion-compiler@1.0.0',\n"
        "    'generated_test': 'generated_test@1.0.0',\n"
        "    'verifier': 'verifier-orchestrator@2.0.0',\n"
        "    'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "    'secret_scanner': 'secret_scanner@0.0.0',\n"
        "    'generator': 'generator@3.0.0+v11',\n"
        "}\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    if component_id == 'comp-seal':\n"
        "        return _Obj(\n"
        "            owners=['pipeline-team'],\n"
        "            source_path='legacy/seal/',\n"
        "            source_hash='sha256:' + '0' * 64,\n"
        "            verifier_version='verifier-orchestrator@2.0.0',\n"
        "        )\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Obj(\n"
        "        spec_bundle_hash=SPEC_HASH,\n"
        "        spec_bundle_parts={'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "        gate_versions=dict(GATE_VERSIONS),\n"
        "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                 'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                 'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root)\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': {\n"
        "            'component_id': component_id,\n"
        "            'criteria': [{'id': 'AC-PLAIN-001', 'covers': 'R-PLAIN-001', 'kind': 'compiled', 'result': 'pass'}],\n"
        "            'requirement_results': {'R-PLAIN-001': 'pass'},\n"
        "            'interface_drift': False,\n"
        "            'mutation_score': 0.92,\n"
        "            'mutation_error': None,\n"
        "            'mutation_threshold': 0.8,\n"
        "            'mutation_mutants': 25,\n"
        "            'mutation_killed': 23,\n"
        "            'mutation_survivors': [],\n"
        "            'assets': [],\n"
        "            'drivers': [],\n"
        "            'overall': 'pass',\n"
        "        },\n"
        "        'license_scan': {\n"
        "            'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'evaluated': True,\n"
        "            'reason': None,\n"
        "            'similarity_score': 0.1,\n"
        "            'block_threshold': 0.7,\n"
        "            'blocked': False,\n"
        "            'matches': [],\n"
        "            'notified': False,\n"
        "            'notification_delivery_error': None,\n"
        "            'cache_hit': False,\n"
        "        },\n"
        "        'secret_scan': {\n"
        "            'scope': 'full',\n"
        "            'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False,\n"
        "            'matches': [],\n"
        "            'allowed': [],\n"
        "            'digests': [],\n"
        "            'unused_allowlist_entries': [],\n"
        "            'notified': False,\n"
        "            'notification_delivery_error': None,\n"
        "            'cache_hit': False,\n"
        "        },\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return dict(SEALED_RESULT)\n"
    )


def _secret_scanner_source(log_path, result):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return dict(RESULT)\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


def _gate_runner_source(log_path):
    return (
        "with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as _f:\n"
        "    _f.write('loaded\\n')\n"
    )


def _capability_verifier_source():
    return (
        "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
        "\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    return {}\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
    )


def _build_repo(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    prov_log = logs / "provenance_checker.log"
    secret_log = logs / "secret_scanner.log"
    gate_log = logs / "component_gate_runner.log"

    _write(repo_root / "specs" / "components" / "seal" / "component.md",
           _component_md("comp-seal", "Seal", True))
    _write(repo_root / "specs" / "components" / "plain" / "component.md",
           _component_md("comp-plain", "Plain", False))

    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
           _provenance_checker_source(prov_log, sealed_result))
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
           _secret_scanner_source(secret_log, scan_result))
    _write(repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py",
           _gate_runner_source(gate_log))
    _write(repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
           _capability_verifier_source())

    return repo_root, prov_log, secret_log, gate_log


def _read_calls(prov_log):
    if not prov_log.exists():
        return []
    return [json.loads(line) for line in prov_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _ids_for(calls, name):
    return [c[1] for c in calls if c[0] == name]


def test_sealed_hit_routes_and_is_copied_verbatim(tmp_path):
    repo_root, prov_log, secret_log, gate_log = _build_repo(tmp_path, SEALED_HIT, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True

    calls = _read_calls(prov_log)
    sealed_ids = _ids_for(calls, "check_sealed_provenance")
    assert sealed_ids and set(sealed_ids) == {"comp-seal"}
    check_ids = _ids_for(calls, "check_provenance")
    assert check_ids and set(check_ids) == {"comp-plain"}
    key_ids = _ids_for(calls, "current_provenance_key")
    assert key_ids and set(key_ids) == {"comp-plain"}

    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT

    assert not gate_log.exists() or gate_log.read_text(encoding="utf-8") == ""


def test_sealed_miss_reports_exact_reason(tmp_path):
    repo_root, prov_log, secret_log, gate_log = _build_repo(tmp_path, SEALED_MISS, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_reasons = [r for r in reasons if "comp-seal" in r]
    assert seal_reasons == [
        "comp-seal: sealed provenance source_changed \u2014 run hotdocs generate comp-seal"
    ]
    assert not gate_log.exists() or gate_log.read_text(encoding="utf-8") == ""


def test_sealed_readiness_ignores_flagged_secret_scan(tmp_path):
    repo_root, prov_log, secret_log, gate_log = _build_repo(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(report, "not_ready_reasons"))
    assert [r for r in reasons if "comp-seal" in r] == []
    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT
    assert not gate_log.exists() or gate_log.read_text(encoding="utf-8") == ""