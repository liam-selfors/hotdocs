# hotdocs-criterion: sha256:0113a0d91074dfe3b2ee1f5fbaf0d692c0657ee3bdbc44c6aa9f5be98b018731
import importlib.util
import sys
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + ' ' + repr(args) + ' ' + repr(sorted(kwargs)) + '\\n')\n"
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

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
        "# Foo\n",
    )

    prelude = _log_prelude(log_path)
    gen = repo_root / "gen"

    # spec-bundle-assembler: owns PreconditionFailure
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:00',\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': ''}\n",
    )

    # provenance-checker: current_provenance_key raises PreconditionFailure
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "import importlib.util\n"
        "import sys\n"
        "from pathlib import Path\n"
        "MESSAGE = " + repr(MESSAGE) + "\n"
        "def _precondition_failure_class():\n"
        "    path = Path(__file__).resolve().parent.parent / 'spec-bundle-assembler' / 'spec_bundle_assembler.py'\n"
        "    spec = importlib.util.spec_from_file_location('spec_bundle_assembler', path)\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    sys.modules['spec_bundle_assembler'] = module\n"
        "    spec.loader.exec_module(module)\n"
        "    return module.PreconditionFailure\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    raise _precondition_failure_class()(MESSAGE)\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        prelude
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [],\n"
        "            'generation_result': {'files': {}, 'model_call_error': None, 'refused': None},\n"
        "            'verification_report': None, 'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': 'x', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prelude
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
        "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'overall': 'pass'}\n",
    )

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
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "def _result():\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return _result()\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = _result()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id)\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo_root, log_path


def _called(log_path):
    return [line.split(" ", 1)[0] for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_ac_gate_017_unbuildable_bundle_ends_generate_with_one_line(tmp_path, capsys, monkeypatch):
    repo_root, log_path = _build_repo(tmp_path)
    monkeypatch.chdir(repo_root)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert code == 1

    expected = "generate: comp-foo: " + MESSAGE
    lines = captured.err.splitlines()
    assert lines == [expected], repr(captured.err)
    assert "Traceback" not in captured.err

    calls = _called(log_path)
    assert "current_provenance_key" in calls, calls
    assert "run_attempts" not in calls, calls