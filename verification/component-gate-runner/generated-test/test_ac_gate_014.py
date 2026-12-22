# hotdocs-criterion: sha256:43cd5361bedadd058d643699c9283c079c0b3ccfd6e98dafb25aeb727b04d89a
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "import pathlib\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    "\n"
)

VERIFICATION_REPORT_SRC = (
    "def _report(overall):\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [\n"
    "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test',\n"
    "             'result': 'pass' if overall == 'pass' else 'fail',\n"
    "             **({} if overall == 'pass' else {\n"
    "                 'failure_detail': {'message': 'x failed', 'expected': 1, 'actual': 2},\n"
    "                 'failure_origin': 'implementation'})},\n"
    "        ],\n"
    "        'requirement_results': {'R-FOO-001': 'pass' if overall == 'pass' else 'fail'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                    'adapter_sha256': 'sha256:' + '0' * 64, 'versions': {'python': '3.12.4'},\n"
    "                    'lockfile_sha256': None}],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
    "\n"
)

LICENSE_SRC = (
    "def _license(component_id):\n"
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
    "\n"
)

SECRET_SRC = (
    "def _secret():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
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
)

PROVENANCE_CHECKER_BODY = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + '0' * 64,\n"
    "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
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
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "        'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model)\n"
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
    "    root = pathlib.Path(repo_root)\n"
    "    gen_dir = root / 'gen' / 'foo'\n"
    "    gen_dir.mkdir(parents=True, exist_ok=True)\n"
    "    (gen_dir / 'foo.py').write_text('new = 2')\n"
    "    test_dir = root / 'verification' / 'foo' / 'generated-test'\n"
    "    test_dir.mkdir(parents=True, exist_ok=True)\n"
    "    (test_dir / 'test_ac_foo_002.py').write_text('# new test')\n"
    "    generation_result = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v11',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'new = 2'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': None,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    attempts = [{\n"
    "        'number': 1, 'outcome': 'verification_failed', 'retry_feedback': [],\n"
    "        'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
    "        'failed_requirements': ['R-FOO-001'], 'transcript_sha256': None,\n"
    "        'reauthored_tests': [],\n"
    "    }]\n"
    "    return {\n"
    "        'passed': PASSED,\n"
    "        'stop_reason': 'passed' if PASSED else 'max_attempts',\n"
    "        'attempts': attempts,\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report('fail'),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report('pass')\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return _license(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_BODY = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _secret()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    r = _secret()\n"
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
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
)

REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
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


def _write_fake(repo_root, slug, body, log_path, passed):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "PASSED = " + repr(passed) + "\n"
        + LOG_HELPER
        + VERIFICATION_REPORT_SRC
        + LICENSE_SRC
        + SECRET_SRC
        + body
    )
    (d / (module + ".py")).write_text(source)


def _build_repo(tmp_path, passed, with_existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    fakes = [
        ("provenance-checker", PROVENANCE_CHECKER_BODY),
        ("spec-bundle-assembler", ASSEMBLER_BODY),
        ("generation-loop", GENERATION_LOOP_BODY),
        ("provenance-tracker", TRACKER_BODY),
        ("verifier-orchestrator", VERIFIER_BODY),
        ("license-scanner", LICENSE_BODY),
        ("secret-scanner", SECRET_BODY),
        ("provenance-writer", WRITER_BODY),
        ("spec-reviewer", REVIEWER_BODY),
    ]
    for slug, body in fakes:
        _write_fake(repo_root, slug, body, log_path, passed)

    acceptance = repo_root / "specs" / "components" / "foo" / "acceptance"
    acceptance.mkdir(parents=True)
    (acceptance / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When bar\n"
        "Then baz\n"
        "```\n"
    )

    if with_existing:
        gen_foo = repo_root / "gen" / "foo"
        gen_foo.mkdir(parents=True)
        (gen_foo / "foo.py").write_text("old = 1")
        tests = repo_root / "verification" / "foo" / "generated-test"
        tests.mkdir(parents=True)
        (tests / "test_ac_foo_001.py").write_text("# old test")

    return repo_root, log_path


def _run(repo_root):
    return component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")


def test_blocked_run_restores_previous_files_and_keeps_failed_copy(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=False, with_existing=True)

    result = _run(repo_root)

    calls = [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in tests_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (tests_dir / "test_ac_foo_001.py").read_text() == "# old test"

    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (failed / "verification" / "generated-test" / "test_ac_foo_002.py").read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist_before(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=False, with_existing=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = _run(repo_root)

    calls = [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, passed=True, with_existing=True)

    result = _run(repo_root)

    calls = [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]
    assert "run_attempts" in calls

    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()