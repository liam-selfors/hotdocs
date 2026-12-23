# hotdocs-criterion: sha256:cfb1c8e398e132f65d374685a9c92f7da4ea90de39ab4599b99f7db2278b17a2
"""AC-GATE-017: a spec bundle that cannot be built ends generate with one line (D425)."""

import importlib.util
import sys
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_header(log_path):
    return (
        "import json\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args],\n"
        "                             'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "\n"
    )


VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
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
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


def _build_repo(repo_root, log_path):
    header = _log_header(log_path)
    assembler_path = repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py"

    # Fixture component spec, needed by the CLI to accept comp-foo.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    # spec-bundle-assembler: defines PreconditionFailure.
    _write(
        assembler_path,
        header
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:00',\n"
        "        'spec': '', 'interface': '', 'constraints': '',\n"
        "        'dependency_interfaces': {}, 'dependency_context': {},\n"
        "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:00', 'dependency_code': 'sha256:00'},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {\n"
        "        'component_id': component_id, 'criterion_id': criterion_id,\n"
        "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "        'testing': '', 'fixtures': {},\n"
        "    }\n",
    )

    # provenance-checker: not sealed; current_provenance_key raises PreconditionFailure.
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        header
        + VERIFICATION_REPORT_SRC
        + "import importlib.util as _ilu\n"
        "\n"
        "_ASSEMBLER_PATH = " + repr(str(assembler_path)) + "\n"
        "_MESSAGE = " + repr(MESSAGE) + "\n"
        "\n"
        "def _precondition_failure_class():\n"
        "    spec = _ilu.spec_from_file_location('fake_spec_bundle_assembler_for_checker', _ASSEMBLER_PATH)\n"
        "    mod = _ilu.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    return mod.PreconditionFailure\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise _precondition_failure_class()(_MESSAGE)\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {\n"
        "        'hit': False, 'reason': 'no manifest',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'environment_changes': [], 'environment_error': None, 'code_changes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n",
    )

    # generation-loop
    _write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        header
        + VERIFICATION_REPORT_SRC
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, bundle, repo_root, model)\n"
        "    return {\n"
        "        'passed': True, 'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': {\n"
        "            'component_id': component_id, 'spec_bundle_hash': 'sha256:00',\n"
        "            'model': model, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
        "            'retry_feedback': retry_feedback, 'mode': 'single',\n"
        "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
        "        },\n"
        "        'verification_report': _report(component_id),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    # provenance-tracker
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {\n"
        "        'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {}, 'verification': None,\n"
        "    }\n",
    )

    # verifier-orchestrator
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        header
        + VERIFICATION_REPORT_SRC
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return _report(component_id)\n",
    )

    # license-scanner
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        header
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "        'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "        'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', repo_root)\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    # secret-scanner
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        header
        + "def _result(scope):\n"
        "    return {\n"
        "        'scope': scope, 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "        'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "        'unused_allowlist_entries': [], 'notified': False,\n"
        "        'notification_delivery_error': None, 'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', paths, repo_root)\n"
        "    return _result('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', repo_root)\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose', repo_root)\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    # provenance-writer
    _write(
        repo_root / "gen" / "provenance-writer" / "provenance_writer.py",
        header
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n",
    )

    # spec-reviewer
    _write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        header
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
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
        "    return 0\n",
    )


def _calls(log_path):
    import json

    if not log_path.exists():
        return []
    return [
        json.loads(line)["call"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_gate_017_unbuildable_bundle_ends_generate_with_one_line(tmp_path, capsys, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert code == 1, (code, captured.out, captured.err)

    expected_line = "generate: comp-foo: " + MESSAGE
    err_lines = captured.err.splitlines()
    assert err_lines == [expected_line], captured.err
    assert "Traceback" not in captured.err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls, calls
    assert "run_attempts" not in calls, calls