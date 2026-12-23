# hotdocs-criterion: sha256:2489c2028b306a4bb2f1f76f549ed77a3375b0a9bafb0439af52bd2eed52e748
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "T = " + repr(T) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = dict(fn=fn)\n"
        "    rec.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=str) + '\\n')\n"
        "def _exists(repo_root):\n"
        "    base = Path(repo_root) / T\n"
        "    return dict(t1=(base / 'test_ac_foo_001.py').exists(),\n"
        "                t2=(base / 'test_ac_foo_002.py').exists())\n"
    )


VERIFICATION_REPORT_SRC = (
    "def _report():\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [\n"
    "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': 'pass'},\n"
    "            {'id': 'AC-FOO-002', 'covers': 'R-FOO-002', 'kind': 'generated-test', 'result': 'pass'},\n"
    "        ],\n"
    "        'requirement_results': {'R-FOO-001': 'pass', 'R-FOO-002': 'pass'},\n"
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
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_fakes(repo_root, log_path, cfg_path):
    gen = repo_root / "gen"
    pre = _prelude(log_path)

    _write(gen / "provenance-checker" / "provenance_checker.py", pre + (
        "CFG = " + repr(str(cfg_path)) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    with open(CFG) as f:\n"
        "        cfg = json.load(f)\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': cfg['reason'],\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': cfg['code_changes'],\n"
        "        'notes': [],\n"
        "    }\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:abc',\n"
        "        'spec': '', 'interface': '', 'constraints': '',\n"
        "        'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "        'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "    }\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    ))

    _write(gen / "generation-loop" / "generation_loop.py", pre + VERIFICATION_REPORT_SRC + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', exists=_exists(repo_root))\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed'}],\n"
        "        'generation_result': {\n"
        "            'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "            'model': model, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
        "            'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None,\n"
        "            'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
        "        },\n"
        "        'verification_report': _report(),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
    ))

    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", pre + VERIFICATION_REPORT_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', exists=_exists(repo_root))\n"
        "    return _report()\n"
    ))

    _write(gen / "license-scanner" / "license_scanner.py", pre + (
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
    ))

    _write(gen / "secret-scanner" / "secret_scanner.py", pre + (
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
    ))

    _write(gen / "provenance-writer" / "provenance_writer.py", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n"
    ))

    _write(gen / "provenance-tracker" / "provenance_tracker.py", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(gen / "spec-reviewer" / "spec_reviewer.py", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _setup(tmp_path, reason, code_changes):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps({"reason": reason, "code_changes": code_changes}))

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    _write(acc / "AC-FOO-001.md", "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n")
    _write(acc / "AC-FOO-002.md", "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n")

    _write(repo_root / T / "test_ac_foo_001.py", "x = 1\n")
    _write(repo_root / T / "test_ac_foo_002.py", "x = 1\n")

    _build_fakes(repo_root, log_path, cfg_path)
    return repo_root, log_path


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _named(calls, name):
    return [c for c in calls if c["fn"] == name]


def test_tests_differ_deletes_changed_test_and_reverifies(tmp_path):
    repo_root, log_path = _setup(tmp_path, "tests differ", [T + "test_ac_foo_002.py"])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    verifies = _named(calls, "verify")
    assert len(verifies) == 1
    assert verifies[0]["exists"]["t2"] is False
    assert verifies[0]["exists"]["t1"] is True
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True
    assert _named(calls, "run_attempts") == []


def test_records_differ_with_no_code_changes_reverifies(tmp_path):
    repo_root, log_path = _setup(tmp_path, "records differ", [])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert field(result, "reverified") is True
    assert list(field(result, "removed_tests")) == []
    assert _named(calls, "run_attempts") == []


def test_gen_code_change_is_never_reverified(tmp_path):
    repo_root, log_path = _setup(
        tmp_path, "spec_bundle_hash differs", ["gen/foo/foo.py", T + "test_ac_foo_001.py"]
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert _named(calls, "verify") == []
    runs = _named(calls, "run_attempts")
    assert len(runs) == 1
    assert runs[0]["exists"]["t1"] is False
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False