# hotdocs-criterion: sha256:934c3d96dc5b9545d7fb79ba2ef8bc45d5cf0d9d1ad190767c14c3079e8655b5
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_BUNDLE_HASH = "sha256:abc123"
SPEC_BUNDLE_PARTS = {"spec": "sha256:111", "dependency_code": "sha256:222"}
GATE_VERSIONS = {"verifier": "v@1"}

GEN_ONE_FILE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_BUNDLE_HASH,
    "model": "m-test",
    "prompt_version": "v12",
    "cache_hit": False,
    "files": {"foo.py": "def run():\n    return 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

GEN_NO_FILES = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_BUNDLE_HASH,
    "model": "m-test",
    "prompt_version": "v12",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "network", "message": "down"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

VERIFICATION = {
    "component_id": "comp-foo",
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
    "overall": "pass",
}

LICENSE = {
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

SECRET = {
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


def attempt(number, outcome, surface_ok, overall):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


LOG_HELPER = (
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': kw}, default=repr) + '\\n')\n"
)


def header(log_path):
    return (
        "import json\n"
        "import uuid\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def build_fakes(repo_root, log_path, loop_result):
    h = header(log_path)

    write_fake(repo_root, "provenance-checker", h + (
        "class _Key:\n"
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
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash, gate_versions=gate_versions)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write_fake(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "            'spec': 's', 'interface': 'i', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_fake(repo_root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "RESULT = " + repr(loop_result) + "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    for a in RESULT['attempts']:\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(a, RESULT['generation_result'], RESULT['verification_report'])\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_fake(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
        "         has_verification=verification_report is not None)\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    aid = '2026-12-23T00:00:00Z-' + uuid.uuid4().hex[:6]\n"
        "    rec = {'attempt_id': aid, 'component_id': component_id, 'timestamp': '2026-12-23T00:00:00Z',\n"
        "           'spec_bundle_hash': spec_bundle_hash, 'generation': generation_result,\n"
        "           'verification': verification_report}\n"
        "    (d / (aid + '.json')).write_text(json.dumps(rec, default=repr))\n"
        "    return json.loads(json.dumps(rec, default=repr))\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    ))

    write_fake(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(VERIFICATION) + "\n"
    ))

    write_fake(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan', component_id=component_id)\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n"
    ))

    write_fake(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan')\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files')\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_fake(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    write_fake(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def setup(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, loop_result)
    return repo_root, log_path


def test_passing_miss_writes_provenance_once_after_scans(tmp_path):
    attempts = [
        attempt(1, "verification_failed", True, "fail"),
        attempt(2, "passed", True, "pass"),
    ]
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": GEN_ONE_FILE,
        "verification_report": VERIFICATION,
        "surface_report": {"ok": True, "findings": []},
    }
    repo_root, log_path = setup(tmp_path, loop_result)

    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    attempts_dir.mkdir(parents=True)
    for i in range(3):
        (attempts_dir / ("2026-01-01T00:00:0" + str(i) + "Z-old" + str(i) + ".json")).write_text("{}")
    assert len([p for p in attempts_dir.iterdir() if p.is_file()]) == 3

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")
    assert field(result, "blocked") is False

    calls = read_log(log_path)
    names = [c["call"] for c in calls]
    assert names.count("write_provenance") == 1
    assert names.count("write_attempt_record") == 2
    wp = names.index("write_provenance")
    assert wp > names.index("license_scanner.scan")
    assert wp > names.index("secret_scanner.scan")
    assert all(i < wp for i, n in enumerate(names) if n == "write_attempt_record")

    inputs = calls[wp]["args"]["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == attempts
    assert inputs["generation_result"] == GEN_ONE_FILE
    assert inputs["verification_report"] == VERIFICATION
    assert inputs["license_scan_result"] == LICENSE
    assert inputs["secret_scan_result"] == SECRET


def test_generation_failed_no_files_writes_no_provenance(tmp_path):
    loop_result = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [attempt(1, "generation_failed", None, None)],
        "generation_result": GEN_NO_FILES,
        "verification_report": None,
        "surface_report": None,
    }
    repo_root, log_path = setup(tmp_path, loop_result)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    names = [c["call"] for c in read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names


def test_surface_failure_writes_no_provenance(tmp_path):
    surface = {
        "ok": False,
        "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}],
    }
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [attempt(1, "surface_failed", False, None)],
        "generation_result": GEN_ONE_FILE,
        "verification_report": None,
        "surface_report": surface,
    }
    repo_root, log_path = setup(tmp_path, loop_result)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    names = [c["call"] for c in read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == surface