# hotdocs-criterion: sha256:b23b6807b14f0cf87a5e4aa0fb2a62232c6c59d4642b61658cd3330a2f40bf36
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEADER = (
    "import json\n"
    "\n"
    "def _d(o):\n"
    "    if hasattr(o, 'to_dict') and callable(getattr(o, 'to_dict')):\n"
    "        return o.to_dict()\n"
    "    if hasattr(o, '__dict__'):\n"
    "        return {k: v for k, v in vars(o).items() if not k.startswith('_')}\n"
    "    return repr(o)\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    rec = {'fn': fn}\n"
    "    rec.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(rec, default=_d) + '\\n')\n"
    "\n"
    "PASS_REPORT = {\n"
    "    'component_id': 'comp-foo',\n"
    "    'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "    'requirement_results': {'R-FOO-001': 'pass'},\n"
    "    'interface_drift': False,\n"
    "    'mutation_score': 0.92,\n"
    "    'mutation_error': None,\n"
    "    'mutation_threshold': 0.8,\n"
    "    'mutation_mutants': 25,\n"
    "    'mutation_killed': 23,\n"
    "    'mutation_survivors': [],\n"
    "    'assets': [],\n"
    "    'drivers': [],\n"
    "    'overall': 'pass',\n"
    "}\n"
    "\n"
)


def write_module(repo_root, slug, log_path, body):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + COMMON_HEADER + body
    (d / (module_name + ".py")).write_text(source)


def provenance_checker_body(reason):
    return (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@2'}\n"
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
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
        "         gate_versions=gate_versions)\n"
        "    return {'hit': False, 'reason': " + repr(reason) + ",\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )


ASSEMBLER_BODY = (
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)


LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'model': model,\n"
    "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "           'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
    "           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "           'isolation': None}\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': gen,\n"
    "            'verification_report': dict(PASS_REPORT),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
)


TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
)


VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, judge_callable=callable(judge),\n"
    "         test_author_callable=callable(test_author))\n"
    "    return dict(PASS_REPORT)\n"
)


LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_BODY = (
    "def _result():\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _result()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _result()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


WRITER_BODY = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
)


REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def committed_manifest():
    return {
        "spec_bundle_hash": "sha256:old",
        "spec_bundle_parts": {"spec": "sha256:olds", "dependency_code": "sha256:oldd"},
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "pipeline_version": "v1",
        "gate_versions": {"verifier": "v@1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-2",
        "verification_report": {"overall": "pass", "criteria": []},
        "license_scan": {"blocked": False},
        "secret_scan": {"flagged": False},
        "assets": [],
        "drivers": [],
    }


def build_repo(repo_root, log_path, reason):
    repo_root.mkdir(parents=True, exist_ok=True)
    write_module(repo_root, "provenance-checker", log_path, provenance_checker_body(reason))
    write_module(repo_root, "spec-bundle-assembler", log_path, ASSEMBLER_BODY)
    write_module(repo_root, "generation-loop", log_path, LOOP_BODY)
    write_module(repo_root, "provenance-tracker", log_path, TRACKER_BODY)
    write_module(repo_root, "verifier-orchestrator", log_path, VERIFIER_BODY)
    write_module(repo_root, "license-scanner", log_path, LICENSE_BODY)
    write_module(repo_root, "secret-scanner", log_path, SECRET_BODY)
    write_module(repo_root, "provenance-writer", log_path, WRITER_BODY)
    write_module(repo_root, "spec-reviewer", log_path, REVIEWER_BODY)
    manifest_dir = repo_root / "gen" / "foo"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / ".provenance.json").write_text(json.dumps(committed_manifest(), indent=2))


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def calls_named(records, name):
    return [r for r in records if r["fn"] == name]


def run_case(tmp_path, case_name, reason):
    repo_root = tmp_path / case_name / "repo"
    log_path = tmp_path / case_name / "calls.log"
    build_repo(repo_root, log_path, reason)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    return result, read_log(log_path)


def test_reverifies_on_hash_formula_or_gates_differ(tmp_path):
    for i, reason in enumerate(["hash formula differs", "gates differ"]):
        result, records = run_case(tmp_path, "case" + str(i), reason)

        assert len(calls_named(records, "verify")) == 1, (reason, records)
        assert calls_named(records, "run_attempts") == [], (reason, records)
        assert calls_named(records, "assemble") == [], (reason, records)

        writes = calls_named(records, "write_provenance")
        assert len(writes) == 1, (reason, records)
        inputs = writes[0]["inputs"]
        assert inputs["gate_versions"] == {"verifier": "v@2"}, (reason, inputs)
        gen = inputs["generation_result"]
        assert gen["spec_bundle_hash"] == "sha256:k", (reason, gen)

        assert field(result, "reverified") is True, (reason, result)


def test_no_reverification_on_gate_versions_differ(tmp_path):
    result, records = run_case(tmp_path, "case_gv", "gate_versions differ")

    assert calls_named(records, "verify") == [], records
    assert len(calls_named(records, "run_attempts")) == 1, records
    assert field(result, "reverified") is False, result