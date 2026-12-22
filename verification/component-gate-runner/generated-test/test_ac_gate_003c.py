# hotdocs-criterion: sha256:115a5541a9758df998fdda9f9dae8fa9c447d602b06f40372e88c58f0110e910
import json
from pathlib import Path

import component_gate_runner


HASH = "sha256:" + "0" * 64
MODEL_CALL_ERROR = {"category": "timeout", "message": "t"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
)


def write_fake(repo_root, slug, body, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


PROVENANCE_CHECKER = (
    "HASH = 'sha256:' + '0' * 64\n"
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = HASH\n"
    "        self.spec_bundle_parts = {'spec': HASH, 'dependency_code': HASH}\n"
    "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "HASH = 'sha256:' + '0' * 64\n"
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': HASH, 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
    "            'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': HASH, 'dependency_code': HASH}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '',\n"
    "            'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "HASH = 'sha256:' + '0' * 64\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "    'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    generation_result = {'component_id': component_id, 'spec_bundle_hash': HASH,\n"
    "        'model': model, 'prompt_version': 'v1', 'cache_hit': False, 'files': {},\n"
    "        'model_call_error': {'category': 'timeout', 'message': 't'}, 'refused': None,\n"
    "        'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None,\n"
    "        'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    attempts = [{'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "        'error_category': 'timeout', 'surface_ok': None, 'overall': None,\n"
    "        'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}]\n"
    "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': attempts,\n"
    "            'generation_result': generation_result, 'verification_report': None,\n"
    "            'surface_report': None}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
    "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'overall': 'pass'}\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return scan(repo_root)\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_003c_model_call_error_blocks(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)
    write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path)
    write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path)
    write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert calls.count("run_attempts") == 1, calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "timeout"
    assert field(error, "message") == "t"
    assert error == MODEL_CALL_ERROR
    assert field(result, "verification") is None