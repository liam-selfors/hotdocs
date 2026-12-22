# hotdocs-criterion: sha256:965329543fb3d65fd76f08bf6295d1223e69f3cd42c2c002ec8477e8294d875f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, data):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'name': name, 'data': data}) + '\\n')\n"
)


VERIFICATION_REPORT_SRC = (
    "def _report(overall):\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.9,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 9,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
)


LICENSE_RESULT_SRC = (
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
    "        'marker': 'fresh-license-scan',\n"
    "    }\n"
)


SECRET_RESULT_SRC = (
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
    "        'marker': 'fresh-secret-scan',\n"
    "    }\n"
)


def _checker_src(hit):
    return (
        "HIT = " + repr(hit) + "\n"
        + VERIFICATION_REPORT_SRC
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                              'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                              'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None, 'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key', {'component_id': component_id})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key', {'component_id': component_id})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance', {'component_id': component_id})\n"
        "    if HIT:\n"
        "        return {\n"
        "            'hit': True, 'reason': None,\n"
        "            'verification_report': _report('pass'),\n"
        "            'license_scan': {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                             'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "                             'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "                             'notification_delivery_error': None, 'cache_hit': False, 'marker': 'stored-license'},\n"
        "            'secret_scan': {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "                            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "                            'unused_allowlist_entries': [], 'notified': False,\n"
        "                            'notification_delivery_error': None, 'cache_hit': False, 'marker': 'stored-secret'},\n"
        "            'environment_changes': [], 'environment_error': None, 'code_changes': [],\n"
        "        }\n"
        "    return {\n"
        "        'hit': False, 'reason': 'no manifest',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'environment_changes': [], 'environment_error': None, 'code_changes': [],\n"
        "    }\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('spec_bundle_assembler.assemble', {'component_id': component_id, 'mode': mode})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "        'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "    }\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('spec_bundle_assembler.assemble_criterion', {'component_id': component_id})\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)


LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('generation_loop.run_attempts', {'component_id': component_id})\n"
    "    return {\n"
    "        'passed': False,\n"
    "        'stop_reason': 'not_retried',\n"
    "        'attempts': [{'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "                      'error_category': 'network', 'surface_ok': None, 'overall': None,\n"
    "                      'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "            'model': model, 'prompt_version': 'v1', 'cache_hit': False, 'files': {},\n"
    "            'model_call_error': {'category': 'network', 'message': 'unreachable'},\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
    "        },\n"
    "        'verification_report': None,\n"
    "        'surface_report': None,\n"
    "    }\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('generation_loop.make_closures', {'model': model})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)


TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('provenance_tracker.write_attempt_record', {'component_id': component_id})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('provenance_tracker.check_readiness', {})\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)


VERIFIER_SRC = (
    VERIFICATION_REPORT_SRC
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verifier_orchestrator.verify', {'component_id': component_id})\n"
    "    return _report('pass')\n"
)


LICENSE_SRC = (
    LICENSE_RESULT_SRC
    + "def scan(component_id, repo_root):\n"
    "    _log('license_scanner.scan', {'component_id': component_id, 'repo_root': repr(repo_root)})\n"
    "    return _license(component_id)\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_SRC = (
    SECRET_RESULT_SRC
    + "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "def scan(repo_root):\n"
    "    _log('secret_scanner.scan', {'repo_root': repr(repo_root)})\n"
    "    return _secret()\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scanner.scan_files', {})\n"
    "    return _secret()\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


WRITER_SRC = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_provenance', {'component_id': component_id})\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_sealed_provenance', {'component_id': component_id})\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('spec_reviewer.open_contradictions', {'component_id': component_id})\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write_fake(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def _build_repo(tmp_path, hit):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n", encoding="utf-8"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
        encoding="utf-8",
    )

    _write_fake(repo_root, "provenance-checker", _checker_src(hit), log_path)
    _write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER_SRC, log_path)
    _write_fake(repo_root, "generation-loop", LOOP_SRC, log_path)
    _write_fake(repo_root, "provenance-tracker", TRACKER_SRC, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path)
    _write_fake(repo_root, "license-scanner", LICENSE_SRC, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SRC, log_path)
    _write_fake(repo_root, "provenance-writer", WRITER_SRC, log_path)
    _write_fake(repo_root, "spec-reviewer", REVIEWER_SRC, log_path)
    return repo_root, log_path


def _read_log(log_path):
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_miss_with_failed_generation_runs_both_scanners(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "test-model")

    calls = _read_log(log_path)
    names = [c["name"] for c in calls]
    assert "generation_loop.run_attempts" in names

    license_calls = [c for c in calls if c["name"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["name"] == "secret_scanner.scan"]
    assert license_calls, "license-scanner's scan was not called: " + repr(names)
    assert secret_calls, "secret-scanner's scan was not called: " + repr(names)

    assert any(
        c["data"]["component_id"] == "comp-foo" and c["data"]["repo_root"] == repr(repo_root)
        for c in license_calls
    ), repr(license_calls)
    assert any(c["data"]["repo_root"] == repr(repo_root) for c in secret_calls), repr(secret_calls)

    license_scan = field(result, "license_scan")
    secret_scan = field(result, "secret_scan")
    assert license_scan is not None
    assert secret_scan is not None
    assert field(license_scan, "marker") == "fresh-license-scan"
    assert field(license_scan, "component_id") == "comp-foo"
    assert field(secret_scan, "marker") == "fresh-secret-scan"
    assert field(secret_scan, "flagged") is False


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, hit=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "test-model")

    assert field(result, "provenance_hit") is True

    names = [c["name"] for c in _read_log(log_path)]
    assert "provenance_checker.check_provenance" in names
    assert "license_scanner.scan" not in names, repr(names)
    assert "secret_scanner.scan" not in names, repr(names)