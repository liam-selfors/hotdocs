# hotdocs-criterion: sha256:98dcdd3467f4287e22f92279f3c952e140ae8de435f5172b280b2b9747388216
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name}) + '\\n')\n"
)


ATTEMPTS = [
    {"number": 1, "outcome": "verification_failed"},
    {"number": 2, "outcome": "passed"},
]


PROVENANCE_CHECKER_SRC = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'd' * 64, 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key')\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key')\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance')\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    return lambda term, local_text, glossary_text: None\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

ASSEMBLER_SRC = (
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "            'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {'component_id': component_id,\n"
    "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-FOO-001': 'pass'}, 'interface_drift': False,\n"
    "            'mutation_score': 0.92, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 25, 'mutation_killed': 23, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'overall': 'pass'}\n"
)

GENERATION_LOOP_SRC = (
    VERIFICATION_REPORT_SRC
    + "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts')\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "           'model': model, 'prompt_version': 'v11', 'cache_hit': False,\n"
    "           'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
    "           'retry_feedback': retry_feedback, 'mode': 'single', 'transcript_sha256': None,\n"
    "           'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'verification_failed'},\n"
    "                         {'number': 2, 'outcome': 'passed'}],\n"
    "            'generation_result': gen,\n"
    "            'verification_report': _report(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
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

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)

VERIFIER_SRC = (
    VERIFICATION_REPORT_SRC
    + "\n"
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return _report(component_id)\n"
)

LICENSE_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SRC = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('scan_files')\n"
    "    return {'scope': 'precommit', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
)


def _write_fake(repo_root, slug, source, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER + "\n" + source
    (d / (module_name + ".py")).write_text(text, encoding="utf-8")


def _calls(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)["call"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_gate_003a_loop_attempts_passed_through(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER_SRC, log_path)
    _write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER_SRC, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER_SRC, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP_SRC, log_path)
    _write_fake(repo_root, "provenance-tracker", TRACKER_SRC, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path)
    _write_fake(repo_root, "license-scanner", LICENSE_SRC, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SRC, log_path)
    _write_fake(repo_root, "provenance-writer", WRITER_SRC, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _calls(log_path)
    assert calls.count("run_attempts") == 1, calls
    assert "make_closures" not in calls, calls

    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "attempts") == ATTEMPTS
    assert len(field(result, "attempts")) == 2
    assert field(field(result, "verification"), "overall") == "pass"