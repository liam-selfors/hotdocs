# hotdocs-criterion: sha256:92f04b9702d6598401fee614107fd8a8936b96ef74e61b4b517c37dc23b3e2de
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HEADER = (
    "import json\n"
    "import os\n"
    "import uuid\n"
    "from pathlib import Path\n"
)


def _log_src(log_path):
    return (
        LOG_HEADER
        + "LOG = " + repr(str(log_path)) + "\n"
        + "def _log(entry):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        + "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
        + "def _get(v, k):\n"
        + "    return v[k] if isinstance(v, dict) else getattr(v, k)\n"
        + "\n"
    )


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
    "gate_version": "secret_scanner@4.0.0+marker-ac-gate-006",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}


def _generation_result(files, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc123",
        "model": "m-test",
        "prompt_version": "v-marker",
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


def _verification_report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": overall}
        ],
        "requirement_results": {"R-FOO-001": overall},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.95,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 20,
        "mutation_killed": 19,
        "mutation_survivors": ["foo.py:1: a -> b"],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _attempt(number, outcome, error_category=None, surface_ok=None, overall=None, failed=None):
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _setup(repo_root, log_path, loop_result):
    gen = repo_root / "gen"
    head = _log_src(log_path)

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        head
        + "class ProvenanceKey:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = 'sha256:abc123'\n"
        + "        self.spec_bundle_parts = " + repr({"spec": "sha256:s1", "dependency_code": "sha256:d1"}) + "\n"
        + "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        + "    return ProvenanceKey()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        + "    return " + repr({
            "hit": False, "reason": "no manifest", "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": [],
        }) + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log({'call': 'check_sealed_provenance'})\n"
        + "    return " + repr({
            "hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None, "source_hash": None,
            "written_at": None,
        }) + "\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        + "    return " + repr({
            "component_id": "comp-foo", "spec_bundle_hash": "sha256:abc123", "spec": "s",
            "interface": "i", "constraints": "c", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None, "spec_bundle_parts": {"spec": "sha256:s1", "dependency_code": "sha256:d1"},
        }) + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log({'call': 'assemble_criterion'})\n"
        + "    return " + repr({
            "component_id": "comp-foo", "criterion_id": "AC-FOO-001", "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": "",
        }) + "\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        head
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', "
        + "'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        + "LOOP = " + repr(loop_result) + "\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        + "                 on_attempt=None):\n"
        + "    _log({'call': 'run_attempts', 'component_id': component_id})\n"
        + "    for a in LOOP['attempts']:\n"
        + "        if on_attempt is not None:\n"
        + "            on_attempt(a, LOOP['generation_result'], LOOP['verification_report'])\n"
        + "    return LOOP\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log({'call': 'make_closures'})\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        + "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        + "    d.mkdir(parents=True, exist_ok=True)\n"
        + "    attempt_id = '2026-12-22T00:00:00Z-' + uuid.uuid4().hex[:12]\n"
        + "    record = {'attempt_id': attempt_id, 'component_id': component_id,\n"
        + "              'timestamp': '2026-12-22T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "              'generation': json.loads(json.dumps(generation_result, default=repr)),\n"
        + "              'verification': json.loads(json.dumps(verification_report, default=repr))}\n"
        + "    (d / (attempt_id + '.json')).write_text(json.dumps(record), encoding='utf-8')\n"
        + "    return record\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        + "    _log({'call': 'check_readiness'})\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log({'call': 'last_requirement_failures'})\n"
        + "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log({'call': 'verify', 'component_id': component_id})\n"
        + "    return " + repr(_verification_report("pass")) + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        head
        + "def scan(component_id, repo_root):\n"
        + "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        + "    return " + repr(LICENSE_RESULT) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        head
        + "def scan(repo_root):\n"
        + "    _log({'call': 'secret_scan'})\n"
        + "    return " + repr(SECRET_RESULT) + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log({'call': 'secret_scan_files'})\n"
        + "    return " + repr(SECRET_RESULT) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        head
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "class MissingInputError(Exception):\n"
        + "    pass\n"
        + "KEYS = ('component_id', 'generation_result', 'verification_report', 'license_scan_result',\n"
        + "        'secret_scan_result', 'provenance_hit', 'attempts', 'attempt_history',\n"
        + "        'gate_versions', 'spec_bundle_parts')\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    got = {}\n"
        + "    for k in KEYS:\n"
        + "        try:\n"
        + "            got[k] = _get(inputs, k)\n"
        + "        except (KeyError, AttributeError):\n"
        + "            got[k] = '<absent>'\n"
        + "    _log({'call': 'write_provenance', 'component_id': component_id, 'inputs': got,\n"
        + "          'is_dict': isinstance(inputs, dict)})\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        + "    return None\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        head
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        + "    return []\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log({'call': 'check'})\n"
        + "    return {}\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    return lambda term, local_text, glossary_text: None\n"
        + "def main(argv=None):\n"
        + "    return 0\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _indices(entries, name):
    return [i for i, e in enumerate(entries) if e["call"] == name]


def test_provenance_written_once_after_scans_with_built_inputs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result({"foo.py": "x = 1\n"})
    report = _verification_report("pass")
    attempts = [
        _attempt(1, "verification_failed", surface_ok=True, overall="fail", failed=["R-FOO-001"]),
        _attempt(2, "passed", surface_ok=True, overall="pass"),
    ]
    loop = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": gen_result,
        "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }
    _setup(repo_root, log_path, loop)

    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    attempts_dir.mkdir(parents=True)
    for i in range(3):
        (attempts_dir / ("2025-01-0" + str(i + 1) + "T00:00:00Z-old" + str(i) + ".json")).write_text(
            "{}", encoding="utf-8"
        )
    assert len(list(attempts_dir.iterdir())) == 3

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = _read_log(log_path)
    wp = _indices(entries, "write_provenance")
    assert len(wp) == 1, entries
    wp_i = wp[0]

    lic = _indices(entries, "license_scan")
    sec = _indices(entries, "secret_scan")
    assert lic and sec, entries
    assert wp_i > max(lic)
    assert wp_i > max(sec)
    for i in _indices(entries, "write_attempt_record"):
        assert wp_i > i

    call = entries[wp_i]
    assert call["component_id"] == COMPONENT_ID
    inputs = call["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == attempts
    assert inputs["generation_result"] == gen_result
    assert inputs["verification_report"] == report
    assert inputs["license_scan_result"] == LICENSE_RESULT
    assert inputs["secret_scan_result"] == SECRET_RESULT


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result({}, {"category": "network", "message": "down"})
    loop = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [_attempt(1, "generation_failed", error_category="network")],
        "generation_result": gen_result,
        "verification_report": None,
        "surface_report": None,
    }
    _setup(repo_root, log_path, loop)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = _read_log(log_path)
    assert _indices(entries, "run_attempts"), entries
    assert _indices(entries, "write_provenance") == []


def test_no_provenance_on_surface_failure(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result({"foo.py": "x = 1\n"})
    surface = {"ok": False, "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    loop = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt(1, "surface_failed", surface_ok=False)],
        "generation_result": gen_result,
        "verification_report": None,
        "surface_report": surface,
    }
    _setup(repo_root, log_path, loop)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = _read_log(log_path)
    assert _indices(entries, "run_attempts"), entries
    assert _indices(entries, "write_provenance") == []
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == surface