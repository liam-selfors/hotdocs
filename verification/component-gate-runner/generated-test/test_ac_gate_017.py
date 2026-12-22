# hotdocs-criterion: sha256:51bbac16c526b3e9781ee8ab1811d1eade1a66d4a97977c1ae649bb615326c5b
"""AC-GATE-017: a spec bundle that cannot be built ends generate with one line (D425)."""

import sys
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def _log_prelude(log_path):
    return (
        "import sys\n"
        "import json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args], "
        "'kwargs': sorted(kwargs)}) + '\\n')\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, log_path):
    # The component's spec file, which the CLI requires to exist.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    gen = repo_root / "gen"
    prelude = _log_prelude(log_path)

    assembler_path = gen / "spec-bundle-assembler" / "spec_bundle_assembler.py"

    # spec-bundle-assembler: defines PreconditionFailure.
    _write(
        assembler_path,
        prelude
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:' + 'a' * 64,\n"
        "                                  'dependency_code': 'sha256:' + 'b' * 64}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': ''}\n",
    )

    # provenance-checker: not sealed; current_provenance_key raises PreconditionFailure.
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "import importlib.util\n"
        "_ASSEMBLER = " + repr(str(assembler_path)) + "\n"
        "_MESSAGE = " + repr(MESSAGE) + "\n"
        "def _precondition_failure_class():\n"
        "    spec = importlib.util.spec_from_file_location('_ac_gate_017_sba', _ASSEMBLER)\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    sys.modules['_ac_gate_017_sba'] = module\n"
        "    spec.loader.exec_module(module)\n"
        "    return module.PreconditionFailure\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise _precondition_failure_class()(_MESSAGE)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,\n"
        "                     spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None,\n"
        "            'environment_changes': [], 'environment_error': None,\n"
        "            'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None,\n"
        "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    report = (
        "{'component_id': 'comp-foo', 'criteria': [], 'requirement_results': {},\n"
        " 'interface_drift': False, 'interface_drift_findings': [],\n"
        " 'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
        " 'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
        " 'assets': [], 'drivers': [], 'overall': 'pass'}"
    )

    # generation-loop
    _write(
        gen / "generation-loop" / "generation_loop.py",
        prelude
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None,\n"
        "            'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    # provenance-tracker
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    # verifier-orchestrator
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prelude
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return " + report + "\n",
    )

    # license-scanner
    _write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', repo_root)\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    # secret-scanner
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', repo_root)\n"
        "    return {'scope': 'precommit', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', repo_root)\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    _log('propose', repo_root)\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    # provenance-writer
    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n",
    )

    # spec-reviewer
    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log('check', repo_root)\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
        "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
        "            'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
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


def test_ac_gate_017_precondition_failure_ends_generate_with_one_line(
    tmp_path, capsys, monkeypatch
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert code == 1

    expected = "generate: comp-foo: " + MESSAGE
    lines = captured.err.splitlines()
    assert lines == [expected], captured.err
    assert "Traceback" not in captured.err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls, calls
    assert "run_attempts" not in calls, calls