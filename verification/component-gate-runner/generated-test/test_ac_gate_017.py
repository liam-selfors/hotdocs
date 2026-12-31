# hotdocs-criterion: sha256:d16841e213b42fed6dd898ca112765fca01d6be3f1b6af7e006da39cd95b29b8
import json
from pathlib import Path

import component_gate_runner


MESSAGE = (
    "corpus is not lint-clean: specs/components/foo/component.md:3: "
    "R-LINT-024: cites D1"
)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': [repr(a) for a in args],\n"
        "                             'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "\n"
        "def _V(component_id):\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
        "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
        "            'overall': 'pass'}\n"
        "\n"
        "def _L(component_id):\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def _S():\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
    )


PROVENANCE_CHECKER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id, repo_root)\n"
    "    raise PreconditionFailure(" + repr(MESSAGE) + ")\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id, repo_root)\n"
    "    return {'hit': True, 'sealed': True, 'reason': None,\n"
    "            'verification_report': {'overall': 'pass'}, 'license_scan': None,\n"
    "            'secret_scan': None, 'owners': ['pipeline-team'],\n"
    "            'source_hash': 'sha256:k', 'written_at': '2026-01-01T00:00:00Z'}\n"
)


SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
    "            'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '',\n"
    "            'glossary': '', 'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id, repo_root)\n"
    "    return {}\n"
)


GENERATION_LOOP = (
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id, bundle, repo_root, model, mode=mode)\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': {'component_id': component_id,\n"
    "                'spec_bundle_hash': 'sha256:h', 'model': 'm', 'prompt_version': 'v1',\n"
    "                'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "                'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
    "                'mode': 'single', 'transcript_sha256': None, 'turns': 1,\n"
    "                'tool_calls': 0, 'isolation': None},\n"
    "            'verification_report': _V(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)


PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)


VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id, repo_root, mutate=mutate)\n"
    "    return _V(component_id)\n"
)


LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id, repo_root)\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)


SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root)\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', paths, repo_root)\n"
    "    result = _S()\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id, repo_root)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id, repo_root)\n"
    "    return {}\n"
)


SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id, repo_root)\n"
    "    return []\n"
)


def _write_stand_ins(repo_root, log_path):
    prelude = _prelude(log_path)
    stand_ins = {
        ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
        ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
        ("generation-loop", "generation_loop"): GENERATION_LOOP,
        ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
        ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
        ("license-scanner", "license_scanner"): LICENSE_SCANNER,
        ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
        ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
        ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
    }
    for (slug, module), body in stand_ins.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(prelude + body, encoding="utf-8")


def _write_component(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )


def _calls(log_path):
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
    _write_stand_ins(repo_root, log_path)
    _write_component(repo_root)
    monkeypatch.chdir(repo_root)

    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    captured = capsys.readouterr()

    assert rc == 1

    expected = "generate: comp-foo: " + MESSAGE
    lines = captured.err.splitlines()
    assert lines == [expected], captured.err
    assert captured.err.rstrip("\n") == expected
    assert "Traceback" not in captured.err

    calls = _calls(log_path)
    assert "current_provenance_key" in calls, calls
    assert "run_attempts" not in calls, calls