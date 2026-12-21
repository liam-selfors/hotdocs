# hotdocs-criterion: sha256:5ecc1ba1ae5b7543faa7282265cab43c7a316ea8d2c9d9549e3ae69e58af6b7c
import json
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prefix(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + chr(10))\n"
    )


def _generation_result(files, model_call_error, refused):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": refused,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _verification_report(criteria):
    requirement_results = {}
    for c in criteria:
        requirement_results[c["covers"]] = c["result"]
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _fail_criterion(cid, covers, origin):
    return {
        "id": cid,
        "covers": covers,
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": "assertion failed", "expected": 1, "actual": 2},
        "failure_origin": origin,
    }


def _pass_criterion(cid, covers):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def _attempt(outcome, error_category, surface_ok, overall, failed):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed,
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _build_repo(repo_root, log_path, loop_result):
    prefix = _log_prefix(log_path)
    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prefix
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "a" * 64) + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prefix
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prefix
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr("sha256:" + "a" * 64) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr({"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        prefix
        + "LOOP_RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return LOOP_RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prefix
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prefix
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'mutation_score': None, 'mutation_error': None,\n"
        "            'mutation_threshold': None, 'mutation_mutants': None, 'mutation_killed': None,\n"
        "            'mutation_survivors': [], 'assets': [], 'drivers': [], 'overall': 'pass'}\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        prefix
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prefix
        + "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prefix
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n",
    )


def _loop_result(outcome, report):
    if outcome == "generation_failed":
        gen = _generation_result({}, {"category": "network", "message": "connection reset"}, None)
        attempt = _attempt(outcome, "network", None, None, [])
        surface = None
    elif outcome == "refused":
        gen = _generation_result({}, None, "spec asks for something unsafe")
        attempt = _attempt(outcome, None, None, None, [])
        surface = None
    elif outcome == "surface_failed":
        gen = _generation_result({"foo.py": "x = 1\n"}, None, None)
        attempt = _attempt(outcome, None, False, None, [])
        surface = {"ok": False, "findings": [{"kind": "import_error", "message": "foo.py fails to import"}]}
    else:
        gen = _generation_result({"foo.py": "x = 1\n"}, None, None)
        attempt = _attempt(outcome, None, True, "fail", ["R-FOO-001"])
        surface = {"ok": True, "findings": []}
    return {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [attempt],
        "generation_result": gen,
        "verification_report": report,
        "surface_report": surface,
    }


@pytest.mark.parametrize(
    "outcome,reason",
    [
        ("generation_failed", "model_call_error"),
        ("surface_failed", "surface_check_failed"),
        ("verification_failed", "verification_failed"),
        ("refused", "refused"),
    ],
)
def test_failed_loop_is_blocked_with_reason_from_last_outcome(tmp_path, outcome, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    report = None
    if outcome == "verification_failed":
        report = _verification_report([_fail_criterion("AC-FOO-001", "R-FOO-001", "implementation")])

    _build_repo(repo_root, log_path, _loop_result(outcome, report))

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_verification_failed_with_only_test_origin_failures_is_test_authoring_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    report = _verification_report([
        _fail_criterion("AC-FOO-001", "R-FOO-001", "test"),
        _pass_criterion("AC-FOO-002", "R-FOO-002"),
    ])
    _build_repo(repo_root, log_path, _loop_result("verification_failed", report))

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"