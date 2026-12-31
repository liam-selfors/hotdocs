# hotdocs-criterion: sha256:490f0955c673d6950c77290b938bb9396c2202db3d572c83629aad3b299dd95c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _conv(v):\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if isinstance(v, dict):\n"
    "        return {str(k): _conv(x) for k, x in v.items()}\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_conv(x) for x in v]\n"
    "    if callable(getattr(v, 'to_dict', None)):\n"
    "        return _conv(v.to_dict())\n"
    "    if callable(v):\n"
    "        return '<callable>'\n"
    "    if hasattr(v, '__dict__'):\n"
    "        return {k: _conv(x) for k, x in vars(v).items()\n"
    "                if not k.startswith('_') and not callable(x)}\n"
    "    return repr(v)\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': _conv(kw)}) + '\\n')\n"
    "\n"
    "class _Obj:\n"
    "    def __init__(self, **kw):\n"
    "        self.__dict__.update(kw)\n"
    "\n"
    "def _V(component_id, criteria=None, overall='pass'):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': list(criteria or []),\n"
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


PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    if SEALED is None:\n"
    "        return None\n"
    "    return _Obj(**SEALED)\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _Obj(spec_bundle_hash='sha256:h',\n"
    "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "                gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "                indirect_code={}, testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': True, 'reason': 'no manifest',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
    "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "           'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
    "           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "           'isolation': None}\n"
    "    report = _V(component_id)\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "               'failed_requirements': [], 'transcript_sha256': None,\n"
    "               'reauthored_tests': []}\n"
    "    if on_attempt is not None:\n"
    "        on_attempt(attempt, gen, report)\n"
    "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
    "            'generation_result': gen, 'verification_report': report,\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': _conv(generation_result),\n"
    "            'verification': _conv(verification_report)}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, mutate=mutate)\n"
    "    return _V(component_id, VERIFY_CRITERIA, VERIFY_OVERALL)\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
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
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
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
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False,\n"
    "          fresh=False):\n"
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


SEALED_KEY = {
    "owners": ["pipeline-team"],
    "source_path": "pipeline/foo/",
    "source_hash": "sha256:k",
    "verifier_version": "verifier-orchestrator@2.0.0",
}

PASS_CRITERIA = [
    {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
    {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
]

FAIL_CRITERIA = [
    {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
    {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "fail",
     "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
     "failure_origin": "implementation"},
]


def expected_report(criteria, overall):
    return {
        "component_id": "comp-foo",
        "criteria": [dict(c) for c in criteria],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def setup_repo(tmp_path, sealed, criteria, overall):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    header = (
        "LOG = " + repr(str(log)) + "\n"
        + "SEALED = " + repr(sealed) + "\n"
        + "VERIFY_CRITERIA = " + repr(criteria) + "\n"
        + "VERIFY_OVERALL = " + repr(overall) + "\n"
    )
    modules = {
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
    for (slug, module), body in modules.items():
        d = repo / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + COMMON + body, encoding="utf-8")
    return repo, log


def read_calls(log):
    lines = Path(log).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def names(calls):
    return [c["fn"] for c in calls]


def test_sealed_component_passing_verification(tmp_path):
    repo, log = setup_repo(tmp_path, SEALED_KEY, PASS_CRITERIA, "pass")
    assert not (repo / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo, "m")

    calls = read_calls(log)
    called = names(calls)
    for never in ("check_provenance", "current_provenance_key", "assemble",
                  "run_attempts", "write_attempt_record", "write_provenance"):
        assert never not in called, (never, called)
    assert called.count("verify") == 1, called
    assert called.count("license_scan") == 1, called
    assert called.count("secret_scan") == 1, called
    assert called.count("write_sealed_provenance") == 1, called

    i_write = called.index("write_sealed_provenance")
    assert i_write > called.index("verify")
    assert i_write > called.index("license_scan")
    assert i_write > called.index("secret_scan")

    wcall = calls[i_write]["args"]
    assert wcall["component_id"] == "comp-foo"
    inputs = wcall["inputs"]
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == expected_report(PASS_CRITERIA, "pass")

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verification(tmp_path):
    repo, log = setup_repo(tmp_path, SEALED_KEY, FAIL_CRITERIA, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    calls = read_calls(log)
    writes = [c for c in calls if c["fn"] == "write_sealed_provenance"]
    assert len(writes) == 1, names(calls)
    assert writes[0]["args"]["inputs"]["verification_report"] == expected_report(FAIL_CRITERIA, "fail")


def test_non_sealed_component_takes_generation_path(tmp_path):
    repo, log = setup_repo(tmp_path, None, PASS_CRITERIA, "pass")

    component_gate_runner.run_component_gates("comp-foo", repo, "m")

    calls = read_calls(log)
    called = names(calls)
    assert "write_sealed_provenance" not in called, called
    assert "make_closures" not in called, called

    expected = [
        "current_provenance_key",
        "check_provenance",
        "assemble",
        "run_attempts",
        "write_attempt_record",
        "license_scan",
        "secret_scan",
        "write_provenance",
    ]
    tracked = [n for n in called if n in expected]
    assert tracked == expected, called