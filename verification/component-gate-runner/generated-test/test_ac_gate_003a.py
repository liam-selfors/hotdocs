# hotdocs-criterion: sha256:53e3db2b8bc5dc9e834dfca223087caa895edb4d2d09bf9ed7b8ba513b159c4e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ATTEMPTS = [
    {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
     "error_category": None, "surface_ok": True, "overall": "fail",
     "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
     "reauthored_tests": []},
    {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-001"],
     "error_category": None, "surface_ok": True, "overall": "pass",
     "failed_requirements": [], "transcript_sha256": None,
     "reauthored_tests": []},
]


LOG_HELPER = (
    "import json\n"
    "def _log(name, **kw):\n"
    "    entry = dict(kw)\n"
    "    entry['call'] = name\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, default=str) + '\\n')\n"
)

GATE_VERSIONS_SRC = (
    "GATE_VERSIONS = {'compiler': 'criterion-compiler@1.0.0', "
    "'generated_test': 'generated_test@1.0.0', "
    "'verifier': 'verifier-orchestrator@5.0.0', "
    "'license_scanner': 'license_scanner@4.0.0-no-reference-corpus', "
    "'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0', "
    "'generator': 'generator@3.0.0+v11'}\n"
)

VERIFICATION_REPORT_SRC = (
    "def _report():\n"
    "    return {'component_id': 'comp-foo',\n"
    "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-FOO-001': 'pass'},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 0.9, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 9, 'mutation_survivors': ['foo.py:1: a -> b'],\n"
    "            'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'b' * 64, 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}],\n"
    "            'drivers': [], 'overall': 'pass'}\n"
)

SECRET_RESULT_SRC = (
    "def _secret():\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

LICENSE_RESULT_SRC = (
    "def _license(component_id):\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
    "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
    "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
    "            'cache_hit': False}\n"
)

PROVENANCE_CHECKER = (
    GATE_VERSIONS_SRC
    + "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'c' * 64, 'dependency_code': 'sha256:' + 'd' * 64}\n"
    "        self.gate_versions = dict(GATE_VERSIONS)\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'b' * 64,\n"
    "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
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
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:' + 'c' * 64, 'dependency_code': 'sha256:' + 'd' * 64}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    VERIFICATION_REPORT_SRC
    + "ATTEMPTS = " + repr(ATTEMPTS) + "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', model=model, mode=mode, max_attempts=max_attempts)\n"
    "    generation_result = {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'model': model, 'prompt_version': 'v12', 'cache_hit': False,\n"
    "        'files': {'foo.py': 'def f():\\n    return 1\\n'}, 'model_call_error': None,\n"
    "        'refused': None, 'retry_feedback': ['R-FOO-001'], 'mode': 'single',\n"
    "        'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [dict(a) for a in ATTEMPTS],\n"
    "            'generation_result': generation_result,\n"
    "            'verification_report': _report(),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

VERIFIER_ORCHESTRATOR = (
    VERIFICATION_REPORT_SRC
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return _report()\n"
)

LICENSE_SCANNER = (
    LICENSE_RESULT_SRC
    + "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return _license(component_id)\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    SECRET_RESULT_SRC
    + "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _secret()\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _secret()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def write_fake(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module + ".py")).write_text(source)


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003a_loop_result_passed_through(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path)
    write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path)
    write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = read_calls(log_path)
    run_attempts_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert len(run_attempts_calls) == 1, calls

    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    attempts = field(result, "attempts")
    assert list(attempts) == ATTEMPTS
    assert len(attempts) == 2
    assert [field(a, "number") for a in attempts] == [1, 2]
    assert [field(a, "outcome") for a in attempts] == ["verification_failed", "passed"]
    assert field(field(result, "verification"), "overall") == "pass"