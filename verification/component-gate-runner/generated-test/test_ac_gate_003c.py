# hotdocs-criterion: sha256:f5860e19879953753e560ff650970bf5aa772e981973c06c6bcd37aeb565b71e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: str(v) for k, v in kw.items()}}) + '\\n')\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
    "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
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
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)

ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model, max_attempts=max_attempts)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
    "           'prompt_version': 'v1', 'cache_hit': False, 'files': {},\n"
    "           'model_call_error': {'category': 'timeout', 'message': 't'}, 'refused': None,\n"
    "           'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None, 'turns': 1,\n"
    "           'tool_calls': 0, 'isolation': None}\n"
    "    attempt = {'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "               'error_category': 'timeout', 'surface_ok': None, 'overall': None,\n"
    "               'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}\n"
    "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': [attempt],\n"
    "            'generation_result': gen, 'verification_report': None, 'surface_report': None}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model)\n"
    "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
    "            lambda bundle: {'result': 'pass', 'rationale': ''})\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': 'x', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
    "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [], 'mutation_score': None,\n"
    "            'mutation_error': None, 'mutation_threshold': None, 'mutation_mutants': None,\n"
    "            'mutation_killed': None, 'mutation_survivors': [], 'assets': [], 'drivers': [],\n"
    "            'overall': 'pass'}\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
)


def write_fake(repo_root, slug, source, log):
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    module = slug.replace("-", "_")
    text = "LOG = " + repr(str(log)) + "\n" + COMMON + source
    (d / (module + ".py")).write_text(text)


def read_log(log):
    if not Path(log).exists():
        return []
    return [json.loads(line) for line in Path(log).read_text().splitlines() if line.strip()]


def test_ac_gate_003c_model_call_error_blocks_with_error_and_null_verification(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log)
    write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER, log)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP, log)
    write_fake(repo_root, "provenance-tracker", TRACKER, log)
    write_fake(repo_root, "verifier-orchestrator", VERIFIER, log)
    write_fake(repo_root, "license-scanner", LICENSE, log)
    write_fake(repo_root, "secret-scanner", SECRET, log)
    write_fake(repo_root, "provenance-writer", WRITER, log)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    assert field(result, "model_call_error") == {"category": "timeout", "message": "t"}
    assert field(result, "verification") is None
    assert field(result, "provenance_hit") is False

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "generation_failed"

    calls = [c["call"] for c in read_log(log)]
    assert calls.count("run_attempts") == 1
    assert "write_provenance" not in calls
    assert "make_closures" not in calls