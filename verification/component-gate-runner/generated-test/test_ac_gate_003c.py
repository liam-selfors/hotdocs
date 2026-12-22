# hotdocs-criterion: sha256:f382036f58c464e8b274d44afb26f12b14266f575e2cea8987996b2a650f04fa
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, *args, **kwargs):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args], "
    "'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
)


def write_fake(repo_root, slug, body, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module_name + ".py")).write_text(src)


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None, 'adapter_sha256': 'sha256:a',\n"
    "            'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, spec_bundle_hash)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id)\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check', targets)\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},\n"
    "            'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    return lambda term, local_text, glossary_text: None\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '', 'interface': '',\n"
    "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '',\n"
    "            'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id, model)\n"
    "    generation_result = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
    "        'prompt_version': 'v11', 'cache_hit': False, 'files': {},\n"
    "        'model_call_error': {'category': 'timeout', 'message': 't'}, 'refused': None,\n"
    "        'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None, 'turns': 1,\n"
    "        'tool_calls': 0, 'isolation': None}\n"
    "    attempts = [{'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "        'error_category': 'timeout', 'surface_ok': None, 'overall': None, 'failed_requirements': [],\n"
    "        'transcript_sha256': None, 'reauthored_tests': []}]\n"
    "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': attempts,\n"
    "            'generation_result': generation_result, 'verification_report': None, 'surface_report': None}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model)\n"
    "    return (lambda bundle: {'model_call_error': None, 'file': None}, lambda bundle: {'result': 'pass'})\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id)\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [], 'mutation_score': None,\n"
    "            'mutation_error': None, 'mutation_threshold': None, 'mutation_mutants': None,\n"
    "            'mutation_killed': None, 'mutation_survivors': [], 'assets': [], 'drivers': [], 'overall': 'pass'}\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET = (
    "def _result(scope):\n"
    "    return {'scope': scope, 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _result('full')\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return _result('precommit')\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id)\n"
    "    return None\n"
)


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003c_model_call_error_blocks_with_error_and_null_verification(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n"
    )

    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)
    write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER, log_path)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path)
    write_fake(repo_root, "provenance-tracker", TRACKER, log_path)
    write_fake(repo_root, "verifier-orchestrator", VERIFIER, log_path)
    write_fake(repo_root, "license-scanner", LICENSE, log_path)
    write_fake(repo_root, "secret-scanner", SECRET, log_path)
    write_fake(repo_root, "provenance-writer", WRITER, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    assert field(result, "model_call_error") == {"category": "timeout", "message": "t"}
    assert field(result, "verification") is None

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "generation_failed"

    calls = read_calls(log_path)
    assert calls.count("run_attempts") == 1
    assert "write_provenance" not in calls
    assert "make_closures" not in calls