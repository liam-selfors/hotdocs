# hotdocs-criterion: sha256:2815750c6687d849de95833b9a9299488667436250784155f318a91eecfa4cda
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


V = {
    "component_id": "comp-foo",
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

L = {
    "component_id": "comp-foo",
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

S = {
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

KEY = {
    "spec_bundle_hash": "sha256:h",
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


def gen_result(files, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def attempt(number, outcome, retry_feedback=None, error_category=None,
            surface_ok=None, overall=None, failed_requirements=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": retry_feedback or [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed_requirements or [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


ATTEMPT1 = attempt(1, "verification_failed", surface_ok=True, overall="fail",
                   failed_requirements=["R-FOO-001"])
ATTEMPT2 = attempt(2, "passed", retry_feedback=["R-FOO-001"], surface_ok=True,
                   overall="pass")
GEN_OK = gen_result({"foo.py": "x = 1\n"})

LOOP_PASS = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [ATTEMPT1, ATTEMPT2],
    "generation_result": GEN_OK,
    "verification_report": V,
    "surface_report": {"ok": True, "findings": []},
}

LOOP_GEN_FAILED = {
    "passed": False,
    "stop_reason": "max_attempts",
    "attempts": [attempt(1, "generation_failed", error_category="network")],
    "generation_result": gen_result({}, {"category": "network", "message": "down"}),
    "verification_report": None,
    "surface_report": None,
}

SURFACE_REPORT = {
    "ok": False,
    "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}],
}

LOOP_SURFACE_FAILED = {
    "passed": False,
    "stop_reason": "max_attempts",
    "attempts": [attempt(1, "surface_failed", surface_ok=False)],
    "generation_result": gen_result({"foo.py": "x = 1\n"}),
    "verification_report": None,
    "surface_report": SURFACE_REPORT,
}


def prelude(log):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name, payload):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'name': name, 'payload': payload}, default=repr) + '\\n')\n"
        "class _Obj(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def build_repo(tmp_path, loop):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    p = prelude(log)

    write_fake(repo_root, "provenance-checker", p + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id])\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id])\n"
        "    return _Obj(" + repr(KEY) + ")\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id, spec_bundle_hash, gate_versions])\n"
        "    return dict(" + repr(MISS) + ")\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write_fake(repo_root, "spec-bundle-assembler", p + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id, mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id])\n"
        "    raise PreconditionFailure('not used')\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', [component_id])\n"
        "    return {}\n"
    ))

    write_fake(repo_root, "generation-loop", p + (
        "LOOP = " + repr(loop) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', [component_id, model, mode, max_attempts])\n"
        "    for entry in LOOP['attempts']:\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(entry, LOOP['generation_result'], LOOP['verification_report'])\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model, seed])\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': None})\n"
    ))

    write_fake(repo_root, "provenance-tracker", p + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id, spec_bundle_hash])\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    n = len(list(d.iterdir()))\n"
        "    attempt_id = '2026-12-30T00:00:' + str(10 + n) + 'Z-fake' + str(n)\n"
        "    record = {'attempt_id': attempt_id, 'component_id': component_id,\n"
        "              'timestamp': '2026-12-30T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "              'generation': json.loads(json.dumps(generation_result, default=repr)),\n"
        "              'verification': json.loads(json.dumps(verification_report, default=repr))}\n"
        "    (d / (attempt_id + '.json')).write_text(json.dumps(record), encoding='utf-8')\n"
        "    return record\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    ))

    write_fake(repo_root, "verifier-orchestrator", p + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', [component_id, mutate])\n"
        "    return dict(" + repr(V) + ")\n"
    ))

    write_fake(repo_root, "license-scanner", p + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', [component_id])\n"
        "    result = dict(" + repr(L) + ")\n"
        "    result['component_id'] = component_id\n"
        "    return result\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    write_fake(repo_root, "secret-scanner", p + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', [])\n"
        "    return dict(" + repr(S) + ")\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    ))

    write_fake(repo_root, "provenance-writer", p + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id, 'inputs': inputs})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    write_fake(repo_root, "spec-reviewer", p + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id])\n"
        "    return []\n"
    ))

    return repo_root, log


def read_log(log):
    lines = log.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def names(calls):
    return [c["name"] for c in calls]


def plant_earlier_attempts(repo_root):
    d = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    d.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        attempt_id = "2020-01-01T00:00:0" + str(i) + "Z-old" + str(i)
        record = {
            "attempt_id": attempt_id,
            "component_id": "comp-foo",
            "timestamp": "2020-01-01T00:00:0" + str(i) + "Z",
            "spec_bundle_hash": "sha256:h",
            "generation": GEN_OK,
            "verification": V,
        }
        (d / (attempt_id + ".json")).write_text(json.dumps(record), encoding="utf-8")
    assert len(list(d.iterdir())) == 3


def test_write_provenance_called_once_after_scans_with_built_inputs(tmp_path):
    repo_root, log = build_repo(tmp_path, LOOP_PASS)
    plant_earlier_attempts(repo_root)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log)
    seq = names(calls)
    assert seq.count("write_provenance") == 1, seq
    wp = seq.index("write_provenance")
    assert "license_scan" in seq and "secret_scan" in seq, seq
    assert seq.index("license_scan") < wp
    assert seq.index("secret_scan") < wp
    assert seq.count("write_attempt_record") == 2, seq
    assert max(i for i, n in enumerate(seq) if n == "write_attempt_record") < wp

    payload = calls[wp]["payload"]
    assert payload["component_id"] == "comp-foo"
    inputs = payload["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == [ATTEMPT1, ATTEMPT2]
    assert inputs["generation_result"] == GEN_OK
    assert inputs["verification_report"] == V
    assert inputs["license_scan_result"] == L
    assert inputs["secret_scan_result"] == S


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    repo_root, log = build_repo(tmp_path, LOOP_GEN_FAILED)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    seq = names(read_log(log))
    assert "run_attempts" in seq, seq
    assert "write_provenance" not in seq, seq


def test_no_provenance_on_surface_failure(tmp_path):
    repo_root, log = build_repo(tmp_path, LOOP_SURFACE_FAILED)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    seq = names(read_log(log))
    assert "run_attempts" in seq, seq
    assert "write_provenance" not in seq, seq
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == SURFACE_REPORT