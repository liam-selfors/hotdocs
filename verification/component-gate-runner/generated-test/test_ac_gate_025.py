# hotdocs-criterion: sha256:c8a74ecc9ca35c9bbd220d4fb7986c531ac210de35d1cedd27c0e2f6849d3a7f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    "\n"
)

V_HELPER = (
    "def _v(component_id, overall):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': overall,\n"
    "    }\n"
    "\n"
)

PROVENANCE_CHECKER_BODY = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = {}\n"
    "        self.testing_hash = 'sha256:e'\n"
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
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': REASON,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': list(NOTES),\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "        'owners': None, 'source_hash': None, 'written_at': None,\n"
    "    }\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {}, 'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id,\n"
    "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "        'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

GENERATION_LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{\n"
    "            'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "            'failed_requirements': [], 'transcript_sha256': None,\n"
    "            'reauthored_tests': [],\n"
    "        }],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _v(component_id, 'pass'),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-aaaaaa',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {},\n"
    "        'verification': None,\n"
    "    }\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, mutate=mutate)\n"
    "    return _v(component_id, VERIFY_OVERALL)\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "        'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "        'block_threshold': None, 'blocked': False, 'matches': [],\n"
    "        'notified': False, 'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_BODY = (
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "        'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "        'notified': False, 'notification_delivery_error': None, 'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _s()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _s()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_BODY = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
)

REVIEWER_BODY = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def write_stand_ins(repo_root, log_path, reason, notes, verify_overall):
    header = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "REASON = " + repr(reason) + "\n"
        + "NOTES = " + repr(list(notes)) + "\n"
        + "VERIFY_OVERALL = " + repr(verify_overall) + "\n"
        + LOG_HELPER
        + V_HELPER
    )
    modules = {
        ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER_BODY,
        ("spec-bundle-assembler", "spec_bundle_assembler"): ASSEMBLER_BODY,
        ("generation-loop", "generation_loop"): GENERATION_LOOP_BODY,
        ("provenance-tracker", "provenance_tracker"): TRACKER_BODY,
        ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_BODY,
        ("license-scanner", "license_scanner"): LICENSE_BODY,
        ("secret-scanner", "secret_scanner"): SECRET_BODY,
        ("provenance-writer", "provenance_writer"): WRITER_BODY,
        ("spec-reviewer", "spec_reviewer"): REVIEWER_BODY,
    }
    for (slug, module_name), body in modules.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module_name + ".py")).write_text(header + body, encoding="utf-8")


def write_component_md(repo_root):
    d = repo_root / "specs" / "components" / "foo"
    d.mkdir(parents=True, exist_ok=True)
    (d / "component.md").write_text(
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


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)["call"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_depends_on_changed_is_not_reverified(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_stand_ins(repo_root, log_path, "depends_on changed", [], "pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert calls.count("run_attempts") == 1, calls
    first_run = calls.index("run_attempts")
    assert "verify" not in calls[:first_run], calls
    assert field(result, "miss_reason") == "depends_on changed"


def test_cli_prints_check_provenance_notes_after_failed_reverify(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_component_md(repo_root)
    log_path = tmp_path / "calls.log"
    note = "couldn't compare depends_on: manifest not committed"
    write_stand_ins(repo_root, log_path, "spec_bundle_hash differs", [note], "fail")

    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )

    out = capsys.readouterr().out
    assert ("note: " + note) in out.splitlines(), out