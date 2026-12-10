# hotdocs-criterion: sha256:4c6aaac4448be0f8686ef149f20fb8b3bc89dfdad5574f0e889eab5143e25daa
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"
GATE_VERSIONS = {"verifier": "v@1"}
SPEC_BUNDLE_HASH = "sha256:abc123"
SPEC_BUNDLE_PARTS = {"spec": "sha256:s1", "dependency_code": "sha256:d1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LICENSE_RESULT = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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

SECRET_RESULT = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}


def gen_result(files, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": "m1",
        "prompt_version": "v12",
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


def verification_report(overall):
    result = "pass" if overall == "pass" else "fail"
    criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": result}
    if result == "fail":
        criterion["failure_detail"] = {"message": "x equals 1 failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": result},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def attempt_entry(number, outcome, surface_ok=None, overall=None, failed=None, error_category=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed or [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


COMMON_HEAD = (
    "import json\n"
    "from pathlib import Path\n"
)

LOG_FN = (
    "def _log(rec):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
)


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def setup_fakes(repo_root, log_path, calls, loop_result):
    head = COMMON_HEAD + "LOG = " + repr(str(log_path)) + "\n" + LOG_FN

    write_fake(repo_root, "provenance-checker", head + (
        "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
        "        self.spec_bundle_parts = dict(SPEC_BUNDLE_PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key'})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write_fake(repo_root, "spec-reviewer", head + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log({'call': 'check'})\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_fake(repo_root, "spec-bundle-assembler", head + (
        "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_BUNDLE_HASH,\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': dict(SPEC_BUNDLE_PARTS)}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion'})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_fake(repo_root, "generation-loop", head + (
        "CALLS = " + repr(calls) + "\n"
        "RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts'})\n"
        "    for attempt, gen, vr in CALLS:\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(attempt, gen, vr)\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_fake(repo_root, "provenance-tracker", head + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    n = len(list(d.iterdir()))\n"
        "    name = '2026-12-10T00:00:0' + str(n) + 'Z-new' + str(n) + '.json'\n"
        "    record = {'attempt_id': name[:-5], 'component_id': component_id,\n"
        "              'timestamp': '2026-12-10T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "              'generation': generation_result, 'verification': verification_report}\n"
        "    (d / name).write_text(json.dumps(record, default=repr))\n"
        "    _log({'call': 'write_attempt_record'})\n"
        "    return record\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_fake(repo_root, "verifier-orchestrator", head + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify'})\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'mutation_score': None, 'mutation_error': None,\n"
        "            'mutation_threshold': None, 'mutation_mutants': None, 'mutation_killed': None,\n"
        "            'mutation_survivors': [], 'assets': [], 'drivers': [], 'overall': 'pass'}\n"
    ))

    write_fake(repo_root, "license-scanner", head + (
        "RESULT = " + repr(LICENSE_RESULT) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ))

    write_fake(repo_root, "secret-scanner", head + (
        "RESULT = " + repr(SECRET_RESULT) + "\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_fake(repo_root, "provenance-writer", head + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id, 'inputs': inputs})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def jsonish(value):
    return json.loads(json.dumps(value))


def seed_earlier_attempts(repo_root):
    d = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    d.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        (d / ("2026-01-01T00:00:0" + str(i) + "Z-old" + str(i) + ".json")).write_text("{}")
    assert len(list(d.iterdir())) == 3


def test_provenance_written_once_after_scans_with_key_gate_versions(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    gen1 = gen_result({"foo.py": "VALUE = 2\n"})
    gen2 = gen_result({"foo.py": "VALUE = 1\n"})
    vr1 = verification_report("fail")
    vr2 = verification_report("pass")
    a1 = attempt_entry(1, "verification_failed", surface_ok=True, overall="fail", failed=["R-FOO-001"])
    a2 = attempt_entry(2, "passed", surface_ok=True, overall="pass")
    calls = [(a1, gen1, vr1), (a2, gen2, vr2)]
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [a1, a2],
        "generation_result": gen2,
        "verification_report": vr2,
        "surface_report": {"ok": True, "findings": []},
    }
    setup_fakes(repo_root, log_path, calls, loop_result)
    seed_earlier_attempts(repo_root)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    log = read_log(log_path)
    names = [r["call"] for r in log]
    writes = [i for i, n in enumerate(names) if n == "write_provenance"]
    assert len(writes) == 1, names
    wp = writes[0]
    assert "license_scan" in names and "secret_scan" in names, names
    assert wp > names.index("license_scan"), names
    assert wp > names.index("secret_scan"), names
    record_idx = [i for i, n in enumerate(names) if n == "write_attempt_record"]
    assert len(record_idx) == 2, names
    assert all(wp > i for i in record_idx), names

    entry = log[wp]
    assert entry["component_id"] == COMPONENT_ID
    inputs = entry["inputs"]
    assert isinstance(inputs, dict)
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == jsonish([a1, a2])
    assert inputs["generation_result"] == jsonish(gen2)
    assert inputs["verification_report"] == jsonish(vr2)
    assert inputs["license_scan_result"] == jsonish(LICENSE_RESULT)
    assert inputs["secret_scan_result"] == jsonish(SECRET_RESULT)


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    err = {"category": "network", "message": "down"}
    gen1 = gen_result({}, model_call_error=err)
    a1 = attempt_entry(1, "generation_failed", error_category="network")
    calls = [(a1, gen1, None)]
    loop_result = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [a1],
        "generation_result": gen1,
        "verification_report": None,
        "surface_report": None,
    }
    setup_fakes(repo_root, log_path, calls, loop_result)
    seed_earlier_attempts(repo_root)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    names = [r["call"] for r in read_log(log_path)]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names


def test_no_provenance_on_surface_failure(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    surface = {"ok": False, "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    gen1 = gen_result({"foo.py": "VALUE = 1\n"})
    a1 = attempt_entry(1, "surface_failed", surface_ok=False)
    calls = [(a1, gen1, None)]
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [a1],
        "generation_result": gen1,
        "verification_report": None,
        "surface_report": surface,
    }
    setup_fakes(repo_root, log_path, calls, loop_result)
    seed_earlier_attempts(repo_root)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    names = [r["call"] for r in read_log(log_path)]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert jsonish(field(result, "surface_report")) == jsonish(surface)