# hotdocs-criterion: sha256:a877fe8012cd3eb97ff3b3f72f11b3446e64399b88d4dd128b06172ba94cdf4f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOGGER = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    entry = {'call': name}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
    "\n"
)

VERIFICATION_REPORT = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "        'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "        'environment_error': None, 'code_changes': [], 'notes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "        'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "        'source_hash': None, 'written_at': None,\n"
    "    }\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:assembled-marker',\n"
    "        'spec': 'spec text', 'interface': 'iface', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "        'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "    }\n"
    "    _log('assemble', component_id=component_id, repo_root=str(repo_root), mode=mode,\n"
    "         bundle_id=id(bundle))\n"
    "    return bundle\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "        'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "        'dependency_interfaces': {}, 'testing': '', 'fixtures': {},\n"
    "    }\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, bundle_id=id(bundle),\n"
    "         bundle_hash=(bundle.get('spec_bundle_hash') if isinstance(bundle, dict) else getattr(bundle, 'spec_bundle_hash', None)),\n"
    "         repo_root=str(repo_root), model=model, mode=mode, max_attempts=max_attempts,\n"
    "         retry_feedback=retry_feedback, seed=seed, seed_is_int=(type(seed) is int),\n"
    "         backend_id=id(llm_backend), backend_token=getattr(llm_backend, 'token', None),\n"
    "         allow_unisolated_exec=allow_unisolated_exec,\n"
    "         on_attempt_callable=callable(on_attempt))\n"
    "    generation_result = {\n"
    "        'component_id': component_id, 'spec_bundle_hash': 'sha256:assembled-marker',\n"
    "        'model': model, 'prompt_version': 'v12', 'cache_hit': False,\n"
    "        'files': {'foo.py': 'X = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
    "        'retry_feedback': retry_feedback, 'mode': mode, 'transcript_sha256': None,\n"
    "        'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
    "    }\n"
    "    attempt = {\n"
    "        'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
    "        'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "        'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': [],\n"
    "    }\n"
    "    return {\n"
    "        'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {}, 'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "        'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "        'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "        'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "def _result(scope):\n"
    "    return {\n"
    "        'scope': scope, 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "        'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "        'notified': False, 'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _result('full')\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return _result('precommit')\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write_fake(repo_root, slug, body, log_path, extra=""):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + LOGGER + extra + body
    (d / (module + ".py")).write_text(source)


class _SentinelBackend:
    token = "sentinel-backend-token"

    def __call__(self, prompt, model, **params):
        raise AssertionError("sentinel backend must not be called")


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002a_miss_assembles_cold_then_runs_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path, VERIFICATION_REPORT)
    _write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path, VERIFICATION_REPORT)
    _write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    _write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    _write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)

    sentinel = _SentinelBackend()

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", seed=3,
        llm_backend=sentinel, retry_feedback=["R-FOO-002"],
        max_attempts=2, mode="agentic", allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    assert names.count("assemble") == 1, names
    assert names.count("run_attempts") == 1, names
    assert names.index("assemble") < names.index("run_attempts"), names
    assert "make_closures" not in names, names

    assemble_entry = entries[names.index("assemble")]
    assert assemble_entry["mode"] == "cold"
    assert assemble_entry["component_id"] == "comp-foo"
    assert assemble_entry["repo_root"] == str(repo_root)

    ra = entries[names.index("run_attempts")]
    assert ra["component_id"] == "comp-foo"
    assert ra["bundle_id"] == assemble_entry["bundle_id"]
    assert ra["bundle_hash"] == "sha256:assembled-marker"
    assert ra["repo_root"] == str(repo_root)
    assert ra["model"] == "m"
    assert ra["mode"] == "agentic"
    assert ra["max_attempts"] == 2
    assert ra["retry_feedback"] == ["R-FOO-002"]
    assert ra["seed"] == 3
    assert ra["seed_is_int"] is True
    assert ra["backend_id"] == id(sentinel)
    assert ra["backend_token"] == "sentinel-backend-token"
    assert ra["allow_unisolated_exec"] is True
    assert ra["on_attempt_callable"] is True