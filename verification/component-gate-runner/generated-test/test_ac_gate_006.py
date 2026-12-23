# hotdocs-criterion: sha256:a33df2b37b5c51b791ecbab63f46dd9d1a65b93c49b8e3fbe2b6290df0dc0682
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"
MODEL = "anthropic:test-model"

GATE_VERSIONS = {"verifier": "v@1"}
SPEC_BUNDLE_HASH = "sha256:abc123"
SPEC_BUNDLE_PARTS = {"spec": "sha256:aa11", "dependency_code": "sha256:bb22"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _attempt(number, outcome, surface_ok, overall, error_category=None):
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


def _generation_result(files, model_call_error=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": MODEL,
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


def _verification_report(overall):
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


LICENSE_SCAN = {
    "component_id": COMPONENT_ID,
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
    "marker": "license-fake",
}

SECRET_SCAN = {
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


LOG_HELPER = (
    "import json\n"
    "def _log(fn, **kw):\n"
    "    rec = dict(kw)\n"
    "    rec['fn'] = fn\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(rec, default=repr, sort_keys=True) + '\\n')\n"
)


def _write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def _header(log_path):
    return "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER


def _install_fakes(repo_root, log_path, loop_result):
    h = _header(log_path)

    _write_module(repo_root, "provenance-checker", h + (
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, gate_versions=gate_versions)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write_module(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    ))

    _write_module(repo_root, "generation-loop", h + (
        "RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id)\n"
        "    for entry in RESULT['attempts']:\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(entry, RESULT['generation_result'], RESULT['verification_report'])\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write_module(repo_root, "provenance-tracker", h + (
        "import uuid\n"
        "from pathlib import Path\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    attempt_id = '2026-12-23T00:00:00Z-' + uuid.uuid4().hex[:8]\n"
        "    record = {'attempt_id': attempt_id, 'component_id': component_id,\n"
        "              'timestamp': '2026-12-23T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "              'generation': json.loads(json.dumps(generation_result, default=repr)),\n"
        "              'verification': json.loads(json.dumps(verification_report, default=repr))}\n"
        "    (d / (attempt_id + '.json')).write_text(json.dumps(record))\n"
        "    return record\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
    ))

    _write_module(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(_verification_report("pass")) + "\n"
    ))

    _write_module(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_SCAN["gate_version"]) + "\n"
    ))

    _write_module(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_SCAN["gate_version"]) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_module(repo_root, "provenance-writer", h + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id,\n"
        "         inputs_is_dict=isinstance(inputs, dict), inputs=inputs)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write_module(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _seed_earlier_attempts(repo_root):
    d = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    d.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        name = "2020-01-01T00:00:0" + str(i) + "Z-old" + str(i) + ".json"
        record = {
            "attempt_id": name[:-5],
            "component_id": COMPONENT_ID,
            "timestamp": "2020-01-01T00:00:0" + str(i) + "Z",
            "spec_bundle_hash": "sha256:old",
            "generation": _generation_result({"foo.py": "old = 1\n"}),
            "verification": _verification_report("fail"),
        }
        (d / name).write_text(json.dumps(record))
    return d


def test_passing_miss_writes_provenance_once_after_scans(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result({"foo.py": "def run():\n    return 1\n"})
    ver_report = _verification_report("pass")
    attempts = [
        _attempt(1, "verification_failed", True, "fail"),
        _attempt(2, "passed", True, "pass"),
    ]
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": gen_result,
        "verification_report": ver_report,
        "surface_report": {"ok": True, "findings": []},
    }
    _install_fakes(repo_root, log_path, loop_result)
    attempts_dir = _seed_earlier_attempts(repo_root)
    assert len([p for p in attempts_dir.iterdir() if p.is_file()]) == 3

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]

    assert names.count("write_attempt_record") == 2
    assert len([p for p in attempts_dir.iterdir() if p.is_file()]) == 5

    assert names.count("write_provenance") == 1, names
    wp_index = names.index("write_provenance")
    assert "license_scan" in names and "secret_scan" in names
    assert names.index("license_scan") < wp_index
    assert names.index("secret_scan") < wp_index
    assert names.index("run_attempts") < wp_index
    for i, n in enumerate(names):
        if n == "write_attempt_record":
            assert i < wp_index

    wp = calls[wp_index]
    assert wp["component_id"] == COMPONENT_ID
    assert wp["inputs_is_dict"] is True
    inputs = wp["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == attempts
    assert inputs["generation_result"] == gen_result
    assert inputs["verification_report"] == ver_report
    assert inputs["license_scan_result"] == LICENSE_SCAN
    assert inputs["secret_scan_result"] == SECRET_SCAN


def test_generation_failed_writes_no_provenance(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result(
        {}, model_call_error={"category": "network", "message": "down"}
    )
    loop_result = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [_attempt(1, "generation_failed", None, None, error_category="network")],
        "generation_result": gen_result,
        "verification_report": None,
        "surface_report": None,
    }
    _install_fakes(repo_root, log_path, loop_result)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    names = [c["fn"] for c in _read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names


def test_surface_failed_writes_no_provenance_and_reports_surface(tmp_path):
    repo_root = tmp_path
    log_path = tmp_path / "calls.log"

    gen_result = _generation_result({"foo.py": "def run():\n    return 1\n"})
    surface_report = {
        "ok": False,
        "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}],
    }
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt(1, "surface_failed", False, None)],
        "generation_result": gen_result,
        "verification_report": None,
        "surface_report": surface_report,
    }
    _install_fakes(repo_root, log_path, loop_result)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    names = [c["fn"] for c in _read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names

    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == surface_report