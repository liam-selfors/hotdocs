# hotdocs-criterion: sha256:04e637f57b918306c0259f91e21a7a81521beb4cd49779e52c965ab1e726e9f1
"""AC-GATE-014 (R-GATE-013): a blocked run leaves gen/<slug>/ and
verification/<slug>/ as they were, moving the run's final files to
.hotdocs/failed/<component_id>/ for inspection."""

import os
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


VERIFICATION_REPORT_SRC = (
    "def _report(overall):\n"
    "    result = 'pass' if overall == 'pass' else 'fail'\n"
    "    crit = {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': result}\n"
    "    if result == 'fail':\n"
    "        crit['failure_detail'] = {'message': 'boom', 'expected': 1, 'actual': 2}\n"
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


def _provenance_checker_src(log_path):
    return _header(log_path) + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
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
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )


def _assembler_src(log_path):
    return _header(log_path) + (
        "class PreconditionFailure(Exception):\n"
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
        "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {\n"
        "        'component_id': component_id, 'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
        "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "        'testing': '', 'fixtures': {},\n"
        "    }\n"
    )


def _generation_loop_src(log_path, passed):
    return _header(log_path) + VERIFICATION_REPORT_SRC + (
        "PASSED = " + repr(passed) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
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
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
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
        "    attempt = {\n"
        "        'number': 1, 'outcome': outcome, 'retry_feedback': [],\n"
        "        'error_category': None, 'surface_ok': True, 'overall': overall,\n"
        "        'failed_requirements': [] if PASSED else ['R-FOO-001'],\n"
        "        'transcript_sha256': None, 'reauthored_tests': [],\n"
        "    }\n"
        "    generation_result = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'foo.py': 'new = 2'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    return {\n"
        "        'passed': PASSED,\n"
        "        'stop_reason': 'passed' if PASSED else 'max_attempts',\n"
        "        'attempts': [attempt],\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': _report(overall),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
    )


def _tracker_src(log_path):
    return _header(log_path) + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {\n"
        "        'attempt_id': '2026-01-01T00:00:00Z-000000',\n"
        "        'component_id': component_id,\n"
        "        'timestamp': '2026-01-01T00:00:00Z',\n"
        "        'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {},\n"
        "        'verification': None,\n"
        "    }\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
    )


def _verifier_src(log_path):
    return _header(log_path) + VERIFICATION_REPORT_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return _report('pass')\n"
    )


def _license_src(log_path):
    return _header(log_path) + (
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "        'evaluated': False,\n"
        "        'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None,\n"
        "        'block_threshold': None,\n"
        "        'blocked': False,\n"
        "        'matches': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
    )


def _secret_src(log_path):
    return _header(log_path) + (
        "def _result(scope):\n"
        "    return {\n"
        "        'scope': scope,\n"
        "        'gate_version': 'secret_scanner@0.0.0',\n"
        "        'flagged': False,\n"
        "        'matches': [],\n"
        "        'allowed': [],\n"
        "        'digests': [],\n"
        "        'unused_allowlist_entries': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _writer_src(log_path):
    return _header(log_path) + (
        "class MissingInputError(Exception):\n"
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
        "    _log('code_files')\n"
        "    return {}\n"
    )


def _reviewer_src(log_path):
    return _header(log_path) + (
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
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(tmp_path, passed, with_existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    gen = repo_root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", _provenance_checker_src(log_path))
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", _assembler_src(log_path))
    _write(gen / "generation-loop" / "generation_loop.py", _generation_loop_src(log_path, passed))
    _write(gen / "provenance-tracker" / "provenance_tracker.py", _tracker_src(log_path))
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", _verifier_src(log_path))
    _write(gen / "license-scanner" / "license_scanner.py", _license_src(log_path))
    _write(gen / "secret-scanner" / "secret_scanner.py", _secret_src(log_path))
    _write(gen / "provenance-writer" / "provenance_writer.py", _writer_src(log_path))
    _write(gen / "spec-reviewer" / "spec_reviewer.py", _reviewer_src(log_path))

    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(
        comp_dir / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )
    _write(comp_dir / "requirements" / "R-FOO-001.md", "# R-FOO-001\n\n**R-FOO-001** — Foo MUST work.\n")
    _write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
    )

    if with_existing:
        _write(gen / "foo" / "foo.py", "old = 1")
        _write(
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
            "# old test",
        )
    return repo_root, log_path


def _run(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")


def test_blocked_run_restores_last_verified_files_and_keeps_failed_copy(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=False, with_existing=True)

    result = _run(repo_root)

    assert log_path.read_text().splitlines().count("run_attempts") == 1
    assert field(result, "blocked") is True

    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(os.listdir(tests_dir)) == ["test_ac_foo_001.py"]
    assert (tests_dir / "test_ac_foo_001.py").read_text() == "# old test"

    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=False, with_existing=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = _run(repo_root)

    assert log_path.read_text().splitlines().count("run_attempts") == 1
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=True, with_existing=True)

    result = _run(repo_root)

    assert log_path.read_text().splitlines().count("run_attempts") == 1
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()