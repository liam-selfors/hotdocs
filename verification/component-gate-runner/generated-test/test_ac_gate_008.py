# hotdocs-criterion: sha256:f7fa852b27d520095e018ab967d81dd7f84363752f6e1a4742a0bff73b7d16b2
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(component_id="comp-foo", containment="contained by the caller"):
    return {
        "component_id": component_id,
        "criteria": [],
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
        "containment": containment,
        "overall": "pass",
    }


def make_gen(model="m", files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": model,
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"} if files is None else files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def make_attempt(number, outcome, error_category=None, surface_ok=True, overall="pass"):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


LOG_HELPER = (
    "def _log(fn, *args):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': list(args)}, default=str) + '\\n')\n"
)


def header(log):
    return "import json\nLOG = " + repr(str(log)) + "\n" + LOG_HELPER


def write_file(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_fakes(repo_root, log, loop_fragment, tracker_raises):
    gen = repo_root / "gen"
    h = header(log)
    v_src = "V_TEMPLATE = " + repr(make_v()) + "\n"

    checker = h + (
        "class Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, str(repo_root))\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, str(repo_root))\n"
        "    return Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    write_file(gen / "provenance-checker" / "provenance_checker.py", checker)

    assembler = h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id)\n"
        "    return {}\n"
    )
    write_file(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler)

    loop = h + loop_fragment + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, str(repo_root), model)\n"
        "    for index, gen_result, report in CALLS:\n"
        "        on_attempt(LOOP['attempts'][index], gen_result, report)\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed)\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': ''})\n"
    )
    write_file(gen / "generation-loop" / "generation_loop.py", loop)

    tracker = h + "RAISE = " + repr(bool(tracker_raises)) + "\n" + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, generation_result, verification_report,\n"
        "         spec_bundle_hash, str(repo_root))\n"
        "    if RAISE:\n"
        "        raise RuntimeError('attempt record write failed')\n"
        "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': dict(generation_result) if isinstance(generation_result, dict) else {},\n"
        "            'verification': verification_report}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write_file(gen / "provenance-tracker" / "provenance_tracker.py", tracker)

    verifier = h + v_src + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id)\n"
        "    v = dict(V_TEMPLATE)\n"
        "    v['component_id'] = component_id\n"
        "    return v\n"
    )
    write_file(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verifier)

    license_src = h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    )
    write_file(gen / "license-scanner" / "license_scanner.py", license_src)

    secret_src = h + (
        "def _result():\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', str(repo_root))\n"
        "    return _result()\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return _result()\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write_file(gen / "secret-scanner" / "secret_scanner.py", secret_src)

    writer = h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )
    write_file(gen / "provenance-writer" / "provenance_writer.py", writer)

    reviewer = h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
    )
    write_file(gen / "spec-reviewer" / "spec_reviewer.py", reviewer)

    write_file(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\ndepends_on: []\n---\n\n# Foo\n",
    )


def read_calls(log, fn):
    if not log.exists():
        return []
    calls = []
    for line in log.read_text().splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["fn"] == fn:
                calls.append(entry["args"])
    return calls


def roundtrip(value):
    return json.loads(json.dumps(value))


def test_write_attempt_record_called_once_per_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

    g1 = make_gen(model="g1", files={}, model_call_error={"category": "truncated_response", "message": "cut off"})
    g2 = make_gen(model="g2", files={"foo.py": "y = 2\n"})
    r2 = make_v(containment="r2 report")
    attempts = [
        make_attempt(1, "generation_failed", error_category="truncated_response", surface_ok=None, overall=None),
        make_attempt(2, "passed"),
    ]
    fragment = (
        "G1 = " + repr(g1) + "\n"
        "G2 = " + repr(g2) + "\n"
        "R2 = " + repr(r2) + "\n"
        "ATTEMPTS = " + repr(attempts) + "\n"
        "LOOP = {'passed': True, 'stop_reason': 'passed', 'attempts': ATTEMPTS,\n"
        "        'generation_result': G2, 'verification_report': R2,\n"
        "        'surface_report': {'ok': True, 'findings': []}}\n"
        "CALLS = [(0, G1, None), (1, G2, R2)]\n"
    )
    write_fakes(repo_root, log, fragment, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log, "write_attempt_record")
    assert len(calls) == 2
    first, second = calls
    assert first[0] == "comp-foo"
    assert first[1] == roundtrip(g1)
    assert first[2] is None
    assert first[3] == "sha256:k"
    assert second[0] == "comp-foo"
    assert second[1] == roundtrip(g2)
    assert second[2] == roundtrip(r2)
    assert second[3] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

    gen_result = make_gen()
    report = make_v()
    attempts = [make_attempt(1, "passed")]
    fragment = (
        "GEN = " + repr(gen_result) + "\n"
        "REPORT = " + repr(report) + "\n"
        "ATTEMPTS = " + repr(attempts) + "\n"
        "LOOP = {'passed': True, 'stop_reason': 'passed', 'attempts': ATTEMPTS,\n"
        "        'generation_result': GEN, 'verification_report': REPORT,\n"
        "        'surface_report': {'ok': True, 'findings': []}}\n"
        "CALLS = [(0, GEN, REPORT)]\n"
    )
    write_fakes(repo_root, log, fragment, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log, "write_attempt_record")
    assert len(calls) == 1
    assert field(result, "blocked") is False