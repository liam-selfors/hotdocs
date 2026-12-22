# hotdocs-criterion: sha256:5abd609fad55bd88286e5f37f2a238ac16f7bf0d6792b487e8d3a72272a29e90
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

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

HIT_LICENSE_SCAN = dict(LICENSE_SCAN, gate_version="license_scanner@4.0.0-stored")
HIT_SECRET_SCAN = dict(SECRET_SCAN, gate_version="secret_scanner@stored")

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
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

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_BUNDLE_HASH,
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "network", "message": "boom"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": False,
    "stop_reason": "not_retried",
    "attempts": [
        {
            "number": 1,
            "outcome": "generation_failed",
            "retry_feedback": [],
            "error_category": "network",
            "surface_ok": None,
            "overall": None,
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": None,
    "surface_report": None,
}

LOG_HELPER = (
    "import json\n"
    "def _log(name, *args):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps([name] + [str(a) for a in args]) + '\\n')\n"
)


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def write_fakes(repo_root, log_path, hit):
    header = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER

    write_module(
        repo_root,
        "provenance-checker",
        header
        + "from types import SimpleNamespace\n"
        + "HIT = " + repr(hit) + "\n"
        + "VREPORT = " + repr(VERIFICATION_REPORT) + "\n"
        + "LSCAN = " + repr(HIT_LICENSE_SCAN) + "\n"
        + "SSCAN = " + repr(HIT_SECRET_SCAN) + "\n"
        + "GATES = " + repr(GATE_VERSIONS) + "\n"
        + "HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', component_id, repo_root)\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', component_id, repo_root)\n"
        + "    return SimpleNamespace(spec_bundle_hash=HASH, spec_bundle_parts=dict(PARTS),\n"
        + "        gate_versions=dict(GATES), assets=[], drivers=[])\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', component_id, repo_root)\n"
        + "    if HIT:\n"
        + "        return {'hit': True, 'reason': None, 'verification_report': VREPORT,\n"
        + "                'license_scan': LSCAN, 'secret_scan': SSCAN, 'environment_changes': []}\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', component_id, repo_root)\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        + "            'written_at': None}\n",
    )

    write_module(
        repo_root,
        "spec-bundle-assembler",
        header
        + "HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble', component_id, repo_root, mode)\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': HASH, 'spec': '',\n"
        + "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        + "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        + "            'hint_code': None, 'spec_bundle_parts': dict(PARTS)}\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        + "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        + "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    write_module(
        repo_root,
        "generation-loop",
        header
        + "LOOP = " + repr(LOOP_RESULT) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        + "    'missing_asset', 'malformed_layout')\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        + "                 on_attempt=None):\n"
        + "    _log('run_attempts', component_id, repo_root, model)\n"
        + "    return LOOP\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures', model, seed, repo_root)\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n",
    )

    write_module(
        repo_root,
        "provenance-tracker",
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record', component_id, repo_root)\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        + "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': {}, 'verification': None}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        + "                    rerun_on_env_drift=False, rerun=None):\n"
        + "    _log('check_readiness', repo_root)\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        + "            'secret_scan': None, 'not_ready_reasons': []}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log('last_requirement_failures', component_id, repo_root)\n"
        + "    return []\n",
    )

    write_module(
        repo_root,
        "verifier-orchestrator",
        header
        + "VREPORT = " + repr(VERIFICATION_REPORT) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify', component_id, repo_root)\n"
        + "    return dict(VREPORT)\n",
    )

    write_module(
        repo_root,
        "license-scanner",
        header
        + "LSCAN = " + repr(LICENSE_SCAN) + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan', component_id, repo_root)\n"
        + "    return dict(LSCAN)\n"
        + "def gate_version(repo_root):\n"
        + "    _log('license_gate_version', repo_root)\n"
        + "    return LSCAN['gate_version']\n",
    )

    write_module(
        repo_root,
        "secret-scanner",
        header
        + "SSCAN = " + repr(SECRET_SCAN) + "\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan', repo_root)\n"
        + "    return dict(SSCAN)\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log('secret_scan_files', repo_root)\n"
        + "    return dict(SSCAN, scope='precommit')\n"
        + "def gate_version(repo_root):\n"
        + "    _log('secret_gate_version', repo_root)\n"
        + "    return SSCAN['gate_version']\n"
        + "def propose(repo_root):\n"
        + "    _log('secret_propose', repo_root)\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write_module(
        repo_root,
        "provenance-writer",
        header
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance', component_id, repo_root)\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance', component_id, repo_root)\n"
        + "    return None\n",
    )

    write_module(
        repo_root,
        "spec-reviewer",
        header
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions', component_id, repo_root)\n"
        + "    return []\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log('check', repo_root)\n"
        + "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        + "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    def judge(term, local_text, glossary_text):\n"
        + "        return None\n"
        + "    return judge\n"
        + "def main(argv=None):\n"
        + "    return 0\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_miss_with_generation_failed_runs_both_scanners(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_fakes(repo_root, log_path, hit=False)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = read_log(log_path)
    names = [c[0] for c in calls]
    assert "check_provenance" in names
    assert "run_attempts" in names

    license_calls = [c for c in calls if c[0] == "license_scan"]
    secret_calls = [c for c in calls if c[0] == "secret_scan"]
    assert license_calls == [["license_scan", "comp-foo", str(repo_root)]]
    assert secret_calls == [["secret_scan", str(repo_root)]]

    assert field(result, "license_scan") == LICENSE_SCAN
    assert field(result, "secret_scan") == SECRET_SCAN


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_fakes(repo_root, log_path, hit=True)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = read_log(log_path)
    names = [c[0] for c in calls]
    assert "check_provenance" in names
    assert "license_scan" not in names
    assert "secret_scan" not in names