# hotdocs-criterion: sha256:daca7c2a190245b623beccf3c9531ed12b01e5a20c5594033fbb832b68fa0344
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _log(name, data):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'fn': name, 'data': data}, default=repr) + '\\n')\n"
    "\n"
    "def _v(component_id, overall='pass', criteria=None):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': criteria if criteria is not None else [],\n"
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
    "        'overall': overall,\n"
    "    }\n"
    "\n"
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
)


PROVENANCE_CHECKER = (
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
    "    _log('current_sealed_key', [component_id])\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', [component_id])\n"
    "    return Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', [component_id, spec_bundle_hash])\n"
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
    "    _log('check_sealed_provenance', [component_id])\n"
    "    return {\n"
    "        'hit': True, 'sealed': True, 'reason': None,\n"
    "        'verification_report': {'overall': 'pass'},\n"
    "        'license_scan': None, 'secret_scan': None,\n"
    "        'owners': ['pipeline-team'], 'source_hash': 'sha256:k',\n"
    "        'written_at': '2026-01-01T00:00:00Z',\n"
    "    }\n"
)


SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', [component_id, mode])\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {}, 'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', [component_id, criterion_id])\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', [component_id])\n"
    "    return {}\n"
)


GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def _attempt(number, feedback):\n"
    "    return {\n"
    "        'number': number, 'outcome': 'verification_failed',\n"
    "        'retry_feedback': feedback, 'error_category': None,\n"
    "        'surface_ok': True, 'overall': 'fail',\n"
    "        'failed_requirements': ['R-FOO-001'],\n"
    "        'transcript_sha256': None, 'reauthored_tests': [],\n"
    "    }\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', {'component_id': component_id, 'model': model, 'mode': mode,\n"
    "                          'max_attempts': max_attempts, 'retry_feedback': retry_feedback,\n"
    "                          'retry_feedback_is_none': retry_feedback is None,\n"
    "                          'seed': seed})\n"
    "    criteria = [{\n"
    "        'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test',\n"
    "        'result': 'fail',\n"
    "        'failure_detail': {'message': 'x equals 1 failed', 'expected': 1, 'actual': 2},\n"
    "        'failure_origin': 'implementation',\n"
    "    }]\n"
    "    return {\n"
    "        'passed': False,\n"
    "        'stop_reason': 'max_attempts',\n"
    "        'attempts': [_attempt(1, []), _attempt(2, ['R-FOO-001']), _attempt(3, ['R-FOO-001'])],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _v(component_id, 'fail', criteria),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', [model, seed])\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass'}\n"
    "    return (test_author, judge)\n"
)


PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', [component_id, spec_bundle_hash])\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {}, 'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness', [])\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', [component_id])\n"
    "    return []\n"
)


VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', [component_id, mutate])\n"
    "    return _v(component_id)\n"
)


LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', [component_id])\n"
    "    return _l(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)


SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', [])\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', [])\n"
    "    r = _s()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', [component_id])\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', [component_id])\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', [component_id])\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check', [])\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


STAND_INS = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "provenance-tracker": PROVENANCE_TRACKER,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "spec-reviewer": SPEC_REVIEWER,
}


def _write_stand_ins(repo_root, log_path):
    for slug, body in STAND_INS.items():
        module = slug.replace("-", "_")
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = "LOG = " + repr(str(log_path)) + "\n" + COMMON + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    entries = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


def test_ac_gate_003b_run_attempts_called_once_without_feedback(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_stand_ins(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(run_calls) == 1, calls
    data = run_calls[0]["data"]
    assert data["retry_feedback_is_none"] is True
    assert data["retry_feedback"] is None
    assert data["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"