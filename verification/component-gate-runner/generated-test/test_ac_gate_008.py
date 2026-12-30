# hotdocs-criterion: sha256:06052b55f4f9ee674c253907f431c420cedef52ba07e308585976da6acad8171
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(component_id="comp-foo", **over):
    v = {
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
        "containment": "contained by the caller",
        "overall": "pass",
    }
    v.update(over)
    return v


def make_l(component_id="comp-foo"):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_g(**over):
    g = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    g.update(over)
    return g


def make_attempt(number, outcome, **over):
    a = {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "pass",
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
    a.update(over)
    return a


KEY = {
    "spec_bundle_hash": "sha256:k",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "gate_versions": {"verifier": "v@1"},
    "assets": [],
    "drivers": [],
    "indirect_code": {},
    "testing_hash": "sha256:e",
}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}


def log_header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': kw}, sort_keys=True, default=repr) + '\\n')\n"
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def build_repo(repo_root, log_path, calls, tracker_raises):
    head = log_header(log_path)

    write_fake(repo_root, "provenance-checker", head + (
        "KEY = " + repr(KEY) + "\n"
        "MISS = " + repr(MISS) + "\n"
        "class Key:\n"
        "    def __init__(self):\n"
        "        for k, v in KEY.items():\n"
        "            setattr(self, k, json.loads(json.dumps(v)))\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k, default)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash)\n"
        "    return json.loads(json.dumps(MISS))\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write_fake(repo_root, "spec-reviewer", head + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
    ))

    write_fake(repo_root, "spec-bundle-assembler", head + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id=component_id)\n"
        "    return {}\n"
    ))

    write_fake(repo_root, "generation-loop", head + (
        "CALLS = " + repr(calls) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    return (lambda bundle: None, lambda bundle: None)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id)\n"
        "    for attempt, g, r in CALLS:\n"
        "        on_attempt(attempt, g, r)\n"
        "    last = CALLS[-1]\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [c[0] for c in CALLS],\n"
        "            'generation_result': last[1], 'verification_report': last[2],\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
    ))

    write_fake(repo_root, "provenance-tracker", head + (
        "RAISES = " + repr(tracker_raises) + "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id, generation_result=generation_result,\n"
        "         verification_report=verification_report, spec_bundle_hash=spec_bundle_hash)\n"
        "    if RAISES:\n"
        "        raise RuntimeError('attempt record write failed')\n"
        "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    write_fake(repo_root, "verifier-orchestrator", head + (
        "V = " + repr(make_v()) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return json.loads(json.dumps(V))\n"
    ))

    write_fake(repo_root, "license-scanner", head + (
        "L = " + repr(make_l()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return json.loads(json.dumps(L))\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    write_fake(repo_root, "secret-scanner", head + (
        "S = " + repr(make_s()) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return json.loads(json.dumps(S))\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return json.loads(json.dumps(S))\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_fake(repo_root, "provenance-writer", head + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def record_calls(log_path):
    return [e["args"] for e in read_log(log_path) if e["call"] == "write_attempt_record"]


def test_on_attempt_writes_one_record_per_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    g1 = make_g(
        prompt_version="v1",
        files={},
        model_call_error={"category": "truncated_response", "message": "reply cut short"},
    )
    g2 = make_g(prompt_version="v2", files={"foo.py": "x = 2\n"})
    r2 = make_v(containment="contained by attempt two")
    a1 = make_attempt(1, "generation_failed", error_category="truncated_response",
                      surface_ok=None, overall=None)
    a2 = make_attempt(2, "passed")
    calls = [(a1, g1, None), (a2, g2, r2)]

    build_repo(repo_root, log_path, calls, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    records = record_calls(log_path)
    assert len(records) == 2, records

    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == g1
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"

    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == g2
    assert second["verification_report"] == r2
    assert second["spec_bundle_hash"] == "sha256:k"


def test_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    calls = [(make_attempt(1, "passed"), make_g(), make_v())]
    build_repo(repo_root, log_path, calls, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    records = record_calls(log_path)
    assert len(records) == 1, records
    assert field(result, "blocked") is False