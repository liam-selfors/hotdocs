# hotdocs-criterion: sha256:11bf015b7d86cc7ee5f17cace9c2e52cb6c2a3e5ffa98d134a67f7cf55a40dee
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': [repr(a) for a in args],\n"
        "                            'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "\n"
        "def _v(component_id):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [],\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': 10,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'containment': 'contained by the caller',\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _provenance_checker(log_path):
    return _header(log_path) + (
        "class Key:\n"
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
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def _spec_reviewer(log_path):
    return _header(log_path) + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
    )


def _spec_bundle_assembler(log_path):
    return _header(log_path) + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode=mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'spec': 'spec text',\n"
        "        'interface': 'interface text',\n"
        "        'constraints': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "        'indirect_code': {},\n"
        "        'testing_hash': 'sha256:e',\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    raise PreconditionFailure('not used in this test')\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id, repo_root)\n"
        "    return {}\n"
    )


def _generation_loop(log_path):
    return _header(log_path) + (
        "def _attempt(number, outcome):\n"
        "    return {'number': number, 'outcome': outcome, 'retry_feedback': [],\n"
        "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "            'failed_requirements': [], 'transcript_sha256': None,\n"
        "            'reauthored_tests': []}\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, bundle, repo_root, model, mode=mode,\n"
        "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,\n"
        "         llm_backend=llm_backend, allow_unisolated_exec=allow_unisolated_exec)\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [_attempt(1, 'verification_failed'), _attempt(2, 'passed')],\n"
        "        'generation_result': {\n"
        "            'component_id': component_id,\n"
        "            'spec_bundle_hash': 'sha256:h',\n"
        "            'model': 'm',\n"
        "            'prompt_version': 'v1',\n"
        "            'cache_hit': False,\n"
        "            'files': {'foo.py': 'x = 1\\n'},\n"
        "            'model_call_error': None,\n"
        "            'refused': None,\n"
        "            'retry_feedback': None,\n"
        "            'mode': 'single',\n"
        "            'transcript_sha256': None,\n"
        "            'turns': 1,\n"
        "            'tool_calls': 0,\n"
        "            'isolation': None,\n"
        "        },\n"
        "        'verification_report': _v(component_id),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
    )


def _provenance_tracker(log_path):
    return _header(log_path) + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    )


def _verifier_orchestrator(log_path):
    return _header(log_path) + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id, repo_root, mutate=mutate)\n"
        "    return _v(component_id)\n"
    )


def _license_scanner(log_path):
    return _header(log_path) + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    )


def _secret_scanner(log_path):
    return _header(log_path) + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return scan(repo_root)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _provenance_writer(log_path):
    return _header(log_path) + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n"
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_003a_loop_attempts_passed_through_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write(repo_root, "provenance-checker", _provenance_checker(log_path))
    _write(repo_root, "spec-reviewer", _spec_reviewer(log_path))
    _write(repo_root, "spec-bundle-assembler", _spec_bundle_assembler(log_path))
    _write(repo_root, "generation-loop", _generation_loop(log_path))
    _write(repo_root, "provenance-tracker", _provenance_tracker(log_path))
    _write(repo_root, "verifier-orchestrator", _verifier_orchestrator(log_path))
    _write(repo_root, "license-scanner", _license_scanner(log_path))
    _write(repo_root, "secret-scanner", _secret_scanner(log_path))
    _write(repo_root, "provenance-writer", _provenance_writer(log_path))

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = _calls(log_path)
    assert calls.count("run_attempts") == 1, calls

    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None

    def attempt(number, outcome):
        return {"number": number, "outcome": outcome, "retry_feedback": [],
                "error_category": None, "surface_ok": True, "overall": "pass",
                "failed_requirements": [], "transcript_sha256": None,
                "reauthored_tests": []}

    expected_attempts = [attempt(1, "verification_failed"), attempt(2, "passed")]
    attempts = field(result, "attempts")
    assert list(attempts) == expected_attempts
    assert len(attempts) == 2

    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"