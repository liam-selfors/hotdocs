# hotdocs-criterion: sha256:40e1f167778a973485f17a00a5bd210be903d2accf073f15fd7561d29f7ffe72
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _preamble(log_path):
    return (
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


_VERIFICATION_REPORT_SRC = (
    "def _report(overall):\n"
    "    result = 'pass' if overall == 'pass' else 'fail'\n"
    "    crit = {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': result}\n"
    "    if result == 'fail':\n"
    "        crit['failure_detail'] = {'message': 'm', 'expected': 1, 'actual': 2}\n"
    "        crit['failure_origin'] = 'implementation'\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [crit],\n"
    "        'requirement_results': {'R-FOO-001': result},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': None,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': None,\n"
    "        'mutation_mutants': None,\n"
    "        'mutation_killed': None,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
    "\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _write_fakes(repo_root, log_path, passed):
    gen = repo_root / "gen"
    pre = _preamble(log_path)

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:03', 'versions': {'python': '3.12.0'},\n"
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
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:01', 'dependency_code': 'sha256:02'}}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + _VERIFICATION_REPORT_SRC
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "PASSED = " + repr(passed) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    root = Path(repo_root)\n"
        "    g = root / 'gen' / 'foo'\n"
        "    g.mkdir(parents=True, exist_ok=True)\n"
        "    (g / 'foo.py').write_text('new = 2')\n"
        "    t = root / 'verification' / 'foo' / 'generated-test'\n"
        "    t.mkdir(parents=True, exist_ok=True)\n"
        "    (t / 'test_ac_foo_002.py').write_text('# new test')\n"
        "    outcome = 'passed' if PASSED else 'verification_failed'\n"
        "    overall = 'pass' if PASSED else 'fail'\n"
        "    attempt = {'number': 1, 'outcome': outcome, 'retry_feedback': [], 'error_category': None,\n"
        "               'surface_ok': True, 'overall': overall,\n"
        "               'failed_requirements': [] if PASSED else ['R-FOO-001'],\n"
        "               'transcript_sha256': None, 'reauthored_tests': []}\n"
        "    generation_result = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "                         'model': model, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "                         'files': {'foo.py': 'new = 2'}, 'model_call_error': None,\n"
        "                         'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
        "                         'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "                         'isolation': None}\n"
        "    return {'passed': PASSED,\n"
        "            'stop_reason': 'passed' if PASSED else 'max_attempts',\n"
        "            'attempts': [attempt],\n"
        "            'generation_result': generation_result,\n"
        "            'verification_report': _report(overall),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + _VERIFICATION_REPORT_SRC
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return _report('pass')\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )


def _write_criterion(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )


def _write_old_files(repo_root):
    _write(repo_root / "gen" / "foo" / "foo.py", "old = 1")
    _write(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        "# old test",
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line]


def test_blocked_run_restores_last_files_and_keeps_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=False)
    _write_criterion(repo_root)
    _write_old_files(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in test_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (test_dir / "test_ac_foo_001.py").read_text() == "# old test"
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=False)
    _write_criterion(repo_root)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=True)
    _write_criterion(repo_root)
    _write_old_files(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()