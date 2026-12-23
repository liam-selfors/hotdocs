# hotdocs-criterion: sha256:596105bb64b1b9965b4ebf6df02b5031927aed59a71f1ce5bad1548ec22c772c
"""AC-GATE-014 (R-GATE-013): a blocked run keeps the last verified files.

A blocked run leaves gen/<slug>/ and verification/<slug>/ exactly as they
were before it. It also leaves the run's final files under
.hotdocs/failed/<component_id>/ for inspection. A passing run keeps its
new files and leaves no failed copy.
"""

from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _log_prelude(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
    )


VERIFICATION_REPORT_SRC = (
    "{\n"
    "    'component_id': 'comp-foo',\n"
    "    'criteria': [\n"
    "        {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test',\n"
    "         'result': 'fail', 'failure_origin': 'implementation',\n"
    "         'failure_detail': {'message': 'm', 'expected': 1, 'actual': 2}},\n"
    "    ],\n"
    "    'requirement_results': {'R-FOO-001': 'fail'},\n"
    "    'interface_drift': False,\n"
    "    'interface_drift_findings': [],\n"
    "    'mutation_score': None,\n"
    "    'mutation_error': None,\n"
    "    'mutation_threshold': None,\n"
    "    'mutation_mutants': None,\n"
    "    'mutation_killed': None,\n"
    "    'mutation_survivors': [],\n"
    "    'assets': [],\n"
    "    'drivers': [],\n"
    "    'overall': 'fail',\n"
    "}"
)

LICENSE_SRC = (
    "{\n"
    "    'component_id': component_id,\n"
    "    'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "    'evaluated': False,\n"
    "    'reason': 'no-reference-corpus',\n"
    "    'similarity_score': None,\n"
    "    'block_threshold': None,\n"
    "    'blocked': False,\n"
    "    'matches': [],\n"
    "    'notified': False,\n"
    "    'notification_delivery_error': None,\n"
    "    'cache_hit': False,\n"
    "}"
)

SECRET_SRC = (
    "{\n"
    "    'scope': 'full',\n"
    "    'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "    'flagged': False,\n"
    "    'matches': [],\n"
    "    'allowed': [],\n"
    "    'digests': [],\n"
    "    'unused_allowlist_entries': [],\n"
    "    'notified': False,\n"
    "    'notification_delivery_error': None,\n"
    "    'cache_hit': False,\n"
    "}"
)


def _write_stand_ins(repo_root, log_path, passed):
    gen = repo_root / "gen"
    pre = _log_prelude(log_path)

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64,\n"
        "                                  'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.',\n"
        "                        'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'},\n"
        "                        'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,\n"
        "                     spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None,\n"
        "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "        'spec': 'spec',\n"
        "        'interface': 'interface',\n"
        "        'constraints': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64,\n"
        "                              'dependency_code': 'sha256:' + 'c' * 64},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': ''}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "PASSED = " + repr(passed) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished',\n"
        "                      'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    root = Path(repo_root)\n"
        "    code = root / 'gen' / 'foo'\n"
        "    code.mkdir(parents=True, exist_ok=True)\n"
        "    (code / 'foo.py').write_text('new = 2')\n"
        "    tests = root / 'verification' / 'foo' / 'generated-test'\n"
        "    tests.mkdir(parents=True, exist_ok=True)\n"
        "    (tests / 'test_ac_foo_002.py').write_text('# new test')\n"
        "    return {\n"
        "        'passed': PASSED,\n"
        "        'stop_reason': 'passed' if PASSED else 'max_attempts',\n"
        "        'attempts': [{\n"
        "            'number': 1, 'outcome': 'verification_failed', 'retry_feedback': [],\n"
        "            'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
        "            'failed_requirements': ['R-FOO-001'], 'transcript_sha256': None,\n"
        "            'reauthored_tests': [],\n"
        "        }],\n"
        "        'generation_result': {\n"
        "            'component_id': component_id,\n"
        "            'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'model': model,\n"
        "            'prompt_version': 'v12',\n"
        "            'cache_hit': False,\n"
        "            'files': {'foo.py': 'new = 2'},\n"
        "            'model_call_error': None,\n"
        "            'refused': None,\n"
        "            'retry_feedback': None,\n"
        "            'mode': 'single',\n"
        "            'transcript_sha256': None,\n"
        "            'turns': 1,\n"
        "            'tool_calls': 0,\n"
        "            'isolation': None,\n"
        "        },\n"
        "        'verification_report': " + VERIFICATION_REPORT_SRC + ",\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3',\n"
        "            'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z',\n"
        "            'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + VERIFICATION_REPORT_SRC + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + LICENSE_SRC + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + SECRET_SRC + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + SECRET_SRC.replace("'full'", "'precommit'") + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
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
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
        "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
        "            'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )


def _setup(tmp_path, passed, existed_before):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    _write_stand_ins(repo_root, log_path, passed)
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven x\nWhen y\nThen z\n```\n",
    )
    if existed_before:
        _write(repo_root / "gen" / "foo" / "foo.py", "old = 1")
        _write(
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
            "# old test",
        )
    return repo_root, log_path


def _run(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")


def test_blocked_run_restores_last_verified_files_and_keeps_failed_copy(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=False, existed_before=True)

    result = _run(repo_root)

    assert "run_attempts" in log_path.read_text().splitlines()
    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in tests_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (tests_dir / "test_ac_foo_001.py").read_text() == "# old test"

    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist_before(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=False, existed_before=False)

    result = _run(repo_root)

    assert "run_attempts" in log_path.read_text().splitlines()
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=True, existed_before=True)

    result = _run(repo_root)

    assert "run_attempts" in log_path.read_text().splitlines()
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()