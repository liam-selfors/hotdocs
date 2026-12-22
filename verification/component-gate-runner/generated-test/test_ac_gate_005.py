# hotdocs-criterion: sha256:353b09b1d5a4d5157daeb89907498b770d5360480a78efc58fa6326fcb8df90d
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': args}, default=str) + '\\n')\n"
    "\n"
)


VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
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
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


LICENSE_RESULT_SRC = (
    "def _license(component_id, marker):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': marker,\n"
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


SECRET_RESULT_SRC = (
    "def _secret(marker):\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': marker,\n"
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
    VERIFICATION_REPORT_SRC
    + LICENSE_RESULT_SRC
    + SECRET_RESULT_SRC
    + "class ProvenanceKey:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:aa'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:bb', 'dependency_code': 'sha256:cc'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@4.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    if HIT:\n"
    "        return {\n"
    "            'hit': True,\n"
    "            'reason': None,\n"
    "            'verification_report': _report(component_id),\n"
    "            'license_scan': _license(component_id, 'license-from-manifest'),\n"
    "            'secret_scan': _secret('secret-from-manifest'),\n"
    "            'environment_changes': [],\n"
    "        }\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)


SPEC_BUNDLE_ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', {'component_id': component_id, 'repo_root': repo_root, 'mode': mode})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:aa',\n"
    "        'spec': 'spec',\n"
    "        'interface': 'interface',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:bb', 'dependency_code': 'sha256:cc'},\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': 'R-FOO-001',\n"
    "        'criterion_text': '',\n"
    "        'requirement_text': '',\n"
    "        'interface': '',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "    }\n"
)


GENERATION_LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', {'component_id': component_id, 'repo_root': repo_root, 'model': model})\n"
    "    generation_result = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:aa',\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': {'category': 'auth', 'message': 'no key'},\n"
    "        'refused': None,\n"
    "        'retry_feedback': None,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    return {\n"
    "        'passed': False,\n"
    "        'stop_reason': 'not_retried',\n"
    "        'attempts': [\n"
    "            {'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "             'error_category': 'auth', 'surface_ok': None, 'overall': None,\n"
    "             'failed_requirements': [], 'transcript_sha256': None,\n"
    "             'reauthored_tests': []},\n"
    "        ],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': None,\n"
    "        'surface_report': None,\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', {'model': model, 'repo_root': repo_root})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)


PROVENANCE_TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness', {'repo_root': repo_root})\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return []\n"
)


VERIFIER_ORCHESTRATOR_BODY = (
    VERIFICATION_REPORT_SRC
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return _report(component_id)\n"
)


LICENSE_SCANNER_BODY = (
    LICENSE_RESULT_SRC
    + "def scan(component_id, repo_root):\n"
    "    _log('license_scan', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return _license(component_id, 'license-from-scanner')\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('license_gate_version', {'repo_root': repo_root})\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_SCANNER_BODY = (
    SECRET_RESULT_SRC
    + "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan', {'repo_root': repo_root})\n"
    "    return _secret('secret-from-scanner')\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', {'repo_root': repo_root})\n"
    "    result = _secret('secret-from-scanner')\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('secret_gate_version', {'repo_root': repo_root})\n"
    "    return 'secret_scanner@4.0.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    _log('secret_propose', {'repo_root': repo_root})\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER_BODY = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return None\n"
)


SPEC_REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', {'component_id': component_id, 'repo_root': repo_root})\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check', {'repo_root': repo_root})\n"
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


FAKES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER_BODY,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER_BODY,
    ("generation-loop", "generation_loop"): GENERATION_LOOP_BODY,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER_BODY,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR_BODY,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER_BODY,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER_BODY,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER_BODY,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER_BODY,
}


def write_fixture(repo_root, log_path, hit):
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = "LOG = " + repr(str(log_path)) + "\nHIT = " + repr(hit) + "\n" + COMMON + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST work.\n", encoding="utf-8"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
        encoding="utf-8",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_named(entries, name):
    return [e for e in entries if e["call"] == name]


def test_miss_with_generation_failed_invokes_both_scanners(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_fixture(repo_root, log_path, hit=False)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    entries = read_log(log_path)
    assert calls_named(entries, "run_attempts"), entries

    license_calls = calls_named(entries, "license_scan")
    assert len(license_calls) == 1, entries
    assert license_calls[0]["args"]["component_id"] == "comp-foo"
    assert license_calls[0]["args"]["repo_root"] == str(repo_root)

    secret_calls = calls_named(entries, "secret_scan")
    assert len(secret_calls) == 1, entries
    assert secret_calls[0]["args"]["repo_root"] == str(repo_root)

    license_scan = field(result, "license_scan")
    secret_scan = field(result, "secret_scan")
    assert license_scan is not None
    assert secret_scan is not None
    assert field(license_scan, "gate_version") == "license-from-scanner"
    assert field(license_scan, "component_id") == "comp-foo"
    assert field(secret_scan, "gate_version") == "secret-from-scanner"
    assert field(secret_scan, "scope") == "full"


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_fixture(repo_root, log_path, hit=True)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    entries = read_log(log_path)
    assert calls_named(entries, "check_provenance"), entries
    assert calls_named(entries, "license_scan") == [], entries
    assert calls_named(entries, "secret_scan") == [], entries
    assert field(result, "provenance_hit") is True