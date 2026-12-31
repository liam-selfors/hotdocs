# hotdocs-criterion: sha256:eb566bb95b98e5626e4ec9cdedb57a995d3825028002d6e5750271aca82d76c5
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"

V = {
    "component_id": COMPONENT_ID,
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
    "component_id": COMPONENT_ID,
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


def gen_result(files, model_call_error=None):
    return {
        "component_id": COMPONENT_ID,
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


GEN_ONE_FILE = gen_result({"foo.py": "x = 1\n"})

ATTEMPTS_PASSED = [
    {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
     "error_category": None, "surface_ok": True, "overall": "fail",
     "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
     "reauthored_tests": []},
    {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-001"],
     "error_category": None, "surface_ok": True, "overall": "pass",
     "failed_requirements": [], "transcript_sha256": None,
     "reauthored_tests": []},
]

LOOP_PASSED = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": ATTEMPTS_PASSED,
    "generation_result": GEN_ONE_FILE,
    "verification_report": V,
    "surface_report": {"ok": True, "findings": []},
}

MODEL_ERROR = {"category": "network", "message": "down"}

LOOP_GEN_FAILED = {
    "passed": False,
    "stop_reason": "max_attempts",
    "attempts": [
        {"number": 1, "outcome": "generation_failed", "retry_feedback": [],
         "error_category": "network", "surface_ok": None, "overall": None,
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []},
    ],
    "generation_result": gen_result({}, MODEL_ERROR),
    "verification_report": None,
    "surface_report": None,
}

SURFACE = {"ok": False, "findings": [
    {"kind": "asset_error", "message": "static/a.js: no interface file"}]}

LOOP_SURFACE_FAILED = {
    "passed": False,
    "stop_reason": "max_attempts",
    "attempts": [
        {"number": 1, "outcome": "surface_failed", "retry_feedback": [],
         "error_category": None, "surface_ok": False, "overall": None,
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []},
    ],
    "generation_result": GEN_ONE_FILE,
    "verification_report": None,
    "surface_report": SURFACE,
}


LOG_FN = (
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': kw}, default=repr) + '\\n')\n"
)


def header(log_path):
    return "import json\nimport os\nLOG = " + repr(str(log_path)) + "\n" + LOG_FN


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def setup_stand_ins(repo_root, log_path, loop, call_on_attempt):
    h = header(log_path)

    checker = h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write_module(repo_root, "provenance-checker", checker)

    assembler = h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '',\n"
        "            'glossary': '', 'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', component_id=component_id)\n"
        "    return {}\n"
    )
    write_module(repo_root, "spec-bundle-assembler", assembler)

    loop_src = h + (
        "LOOP = " + repr(loop) + "\n"
        "CALL_ON_ATTEMPT = " + repr(call_on_attempt) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id)\n"
        "    if CALL_ON_ATTEMPT and on_attempt is not None:\n"
        "        for entry in LOOP['attempts']:\n"
        "            on_attempt(entry, LOOP['generation_result'], LOOP['verification_report'])\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )
    write_module(repo_root, "generation-loop", loop_src)

    tracker = h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    d = os.path.join(str(repo_root), '.hotdocs', 'attempts', component_id)\n"
        "    os.makedirs(d, exist_ok=True)\n"
        "    n = len(os.listdir(d))\n"
        "    attempt_id = '2026-12-31T00:00:' + str(n).zfill(2) + 'Z-new' + str(n)\n"
        "    rec = {'attempt_id': attempt_id, 'component_id': component_id,\n"
        "           'timestamp': '2026-12-31T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "           'generation': generation_result, 'verification': verification_report}\n"
        "    with open(os.path.join(d, attempt_id + '.json'), 'w', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(rec, default=repr))\n"
        "    return json.loads(json.dumps(rec, default=repr))\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    )
    write_module(repo_root, "provenance-tracker", tracker)

    verifier = h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "V = " + repr(V) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', component_id=component_id, mutate=mutate)\n"
        "    return V\n"
    )
    write_module(repo_root, "verifier-orchestrator", verifier)

    license_src = h + (
        "L = " + repr(L) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return L\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    )
    write_module(repo_root, "license-scanner", license_src)

    secret_src = h + (
        "S = " + repr(S) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root=str(repo_root))\n"
        "    return S\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = dict(S)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write_module(repo_root, "secret-scanner", secret_src)

    writer = h + (
        "def _plain(inputs):\n"
        "    if isinstance(inputs, dict):\n"
        "        return dict(inputs)\n"
        "    return {k: v for k, v in vars(inputs).items()}\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, inputs=_plain(inputs))\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )
    write_module(repo_root, "provenance-writer", writer)

    reviewer = h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    write_module(repo_root, "spec-reviewer", reviewer)


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(tmp_path, loop, call_on_attempt, pre_existing_attempt_files=0):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    setup_stand_ins(repo_root, log_path, loop, call_on_attempt)
    if pre_existing_attempt_files:
        d = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
        d.mkdir(parents=True)
        for i in range(pre_existing_attempt_files):
            (d / ("2026-01-01T00:00:0" + str(i) + "Z-old" + str(i) + ".json")).write_text("{}", encoding="utf-8")
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")
    return result, read_log(log_path), repo_root


def test_passing_miss_writes_provenance_once_after_both_scans(tmp_path):
    result, calls, repo_root = run(tmp_path, LOOP_PASSED, True, pre_existing_attempt_files=3)
    names = [c["call"] for c in calls]

    writes = [i for i, n in enumerate(names) if n == "write_provenance"]
    assert len(writes) == 1, names
    wp = writes[0]
    assert "license_scan" in names, names
    assert "secret_scan" in names, names
    assert wp > max(i for i, n in enumerate(names) if n == "license_scan"), names
    assert wp > max(i for i, n in enumerate(names) if n == "secret_scan"), names

    args = calls[wp]["args"]
    assert args["component_id"] == COMPONENT_ID
    inputs = args["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == ATTEMPTS_PASSED
    assert inputs["generation_result"] == GEN_ONE_FILE
    assert inputs["verification_report"] == V
    assert inputs["license_scan_result"] == L
    assert inputs["secret_scan_result"] == S


def test_generation_failed_writes_no_provenance(tmp_path):
    result, calls, repo_root = run(tmp_path, LOOP_GEN_FAILED, False)
    names = [c["call"] for c in calls]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names


def test_surface_failed_writes_no_provenance(tmp_path):
    result, calls, repo_root = run(tmp_path, LOOP_SURFACE_FAILED, False)
    names = [c["call"] for c in calls]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == SURFACE