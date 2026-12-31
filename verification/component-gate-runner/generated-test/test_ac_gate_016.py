# hotdocs-criterion: sha256:b7a0ed919166d544a9c3a70cbf6b46f1862c87672b2a272ecbb9c60ea08413b4
import sys
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "from types import SimpleNamespace\n"
    "\n"
    "def _log(name):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(name + '\\n')\n"
    "\n"
    "def _V(component_id):\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "            'overall': 'pass'}\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key')\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key')\n"
    "    return SimpleNamespace(\n"
    "        spec_bundle_hash='sha256:h',\n"
    "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        gate_versions={'verifier': 'v@1'},\n"
    "        assets=[], drivers=[], indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance')\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers')\n"
    "    return {}\n"
)

GENERATION_LOOP_TAIL = (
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
    "    report = _V(component_id)\n"
    "    report['criteria'] = [dict(CRITERION)]\n"
    "    report['requirement_results'] = {'R-FOO-002': 'fail'}\n"
    "    report['overall'] = 'fail'\n"
    "    return {\n"
    "        'passed': False,\n"
    "        'stop_reason': 'max_attempts',\n"
    "        'attempts': [{'number': 1, 'outcome': 'verification_failed', 'retry_feedback': [],\n"
    "                      'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
    "                      'failed_requirements': ['R-FOO-002'], 'transcript_sha256': None,\n"
    "                      'reauthored_tests': []}],\n"
    "        'generation_result': {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "                              'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "                              'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "                              'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "                              'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "                              'isolation': None},\n"
    "        'verification_report': report,\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify')\n"
    "    return _V(component_id)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_SCANNER = (
    "def _S():\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return _S()\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class InvalidSealedInputError(Exception):\n"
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
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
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
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, criterion):
    log = repo_root / "calls.log"
    header = "LOG = " + repr(str(log)) + "\n" + COMMON
    gen = repo_root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", header + PROVENANCE_CHECKER)
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + SPEC_BUNDLE_ASSEMBLER)
    _write(
        gen / "generation-loop" / "generation_loop.py",
        header + "CRITERION = " + repr(criterion) + "\n\n" + GENERATION_LOOP_TAIL,
    )
    _write(gen / "provenance-tracker" / "provenance_tracker.py", header + PROVENANCE_TRACKER)
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", header + VERIFIER_ORCHESTRATOR)
    _write(gen / "license-scanner" / "license_scanner.py", header + LICENSE_SCANNER)
    _write(gen / "secret-scanner" / "secret_scanner.py", header + SECRET_SCANNER)
    _write(gen / "provenance-writer" / "provenance_writer.py", header + PROVENANCE_WRITER)
    _write(gen / "spec-reviewer" / "spec_reviewer.py", header + SPEC_REVIEWER)

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n",
    )
    return log


def _run(tmp_path, capsys, criterion):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, criterion)
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return code, captured.out, captured.err, calls


def test_failing_comparison_is_shown_with_expected_and_cut_actual(tmp_path, capsys):
    criterion = {
        "id": "AC-FOO-002",
        "covers": "R-FOO-002",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {
            "message": "kind differs",
            "expected": "value_conflict",
            "actual": "x" * 400,
        },
    }
    code, out, err, calls = _run(tmp_path, capsys, criterion)
    assert "run_attempts" in calls
    assert code == 1
    text = out + err
    lines = text.splitlines()
    assert "AC-FOO-002: kind differs" in text
    assert "  expected: 'value_conflict'" in lines
    expected_actual = "  actual: " + repr("x" * 400)[:300]
    assert expected_actual in lines
    assert len(repr("x" * 400)[:300]) == 300


def test_failure_detail_with_only_message_prints_no_comparison(tmp_path, capsys):
    criterion = {
        "id": "AC-FOO-002",
        "covers": "R-FOO-002",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {"message": "kind differs"},
    }
    code, out, err, calls = _run(tmp_path, capsys, criterion)
    assert "run_attempts" in calls
    assert code == 1
    text = out + err
    assert "AC-FOO-002: kind differs" in text
    for line in text.splitlines():
        assert not line.startswith("  expected:"), line
        assert not line.startswith("  actual:"), line