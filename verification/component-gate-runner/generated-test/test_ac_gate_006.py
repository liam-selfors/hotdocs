# hotdocs-criterion: sha256:f4c584e3b4a0260933947389f81ec4926c6ee398c815aa4e2213ed0259c6b804
"""AC-GATE-006: provenance is written once, after both scans, only when the
loop's last generation produced files and a verification report ran."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:" + "a" * 64
SPEC_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
GATE_VERSIONS = {"verifier": "v@1"}

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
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

GEN_RESULT_EMPTY = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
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

VERIFICATION_REPORT = {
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

SURFACE_OK = {"ok": True, "findings": []}
SURFACE_FAIL = {
    "ok": False,
    "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}],
}


def attempt(number, outcome, surface_ok, overall, error_category=None):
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


def prelude(log_path):
    return (
        "import json\n"
        "import os\n"
        "import uuid\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = dict(kw)\n"
        "    rec['fn'] = fn\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=str) + '\\n')\n"
    )


def write_fake(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(prelude(log_path) + body)


def build_repo(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    write_fake(
        repo_root,
        "provenance-checker",
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_PARTS) + "\n"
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
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
        log_path,
    )

    write_fake(
        repo_root,
        "spec-bundle-assembler",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
        log_path,
    )

    write_fake(
        repo_root,
        "generation-loop",
        "LOOP = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    for a in LOOP['attempts']:\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(a, LOOP['generation_result'], LOOP['verification_report'])\n"
        "    return dict(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
        log_path,
    )

    write_fake(
        repo_root,
        "provenance-tracker",
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    d = os.path.join(str(repo_root), '.hotdocs', 'attempts', component_id)\n"
        "    os.makedirs(d, exist_ok=True)\n"
        "    ts = '2026-10-25T14:32:01Z'\n"
        "    aid = ts + '-' + uuid.uuid4().hex[:6]\n"
        "    rec = {'attempt_id': aid, 'component_id': component_id, 'timestamp': ts,\n"
        "           'spec_bundle_hash': spec_bundle_hash, 'generation': generation_result,\n"
        "           'verification': verification_report}\n"
        "    with open(os.path.join(d, aid.replace(':', '-') + '.json'), 'w') as f:\n"
        "        f.write(json.dumps(rec, default=str))\n"
        "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash)\n"
        "    return json.loads(json.dumps(rec, default=str))\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n",
        log_path,
    )

    write_fake(
        repo_root,
        "verifier-orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
        log_path,
    )

    write_fake(
        repo_root,
        "license-scanner",
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
        log_path,
    )

    write_fake(
        repo_root,
        "secret-scanner",
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
        log_path,
    )

    write_fake(
        repo_root,
        "provenance-writer",
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    inp = inputs if isinstance(inputs, dict) else dict(vars(inputs))\n"
        "    _log('write_provenance', component_id=component_id, repo_root=str(repo_root), inputs=inp)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
        log_path,
    )

    write_fake(
        repo_root,
        "spec-reviewer",
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
        log_path,
    )

    return repo_root, log_path


def read_log(log_path):
    return [json.loads(line) for line in Path(log_path).read_text().splitlines() if line.strip()]


def names(calls):
    return [c["fn"] for c in calls]


def test_write_provenance_once_after_scans_with_exact_inputs(tmp_path):
    attempts = [
        attempt(1, "verification_failed", True, "fail"),
        attempt(2, "passed", True, "pass"),
    ]
    loop = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": GEN_RESULT,
        "verification_report": VERIFICATION_REPORT,
        "surface_report": SURFACE_OK,
    }
    repo_root, log_path = build_repo(tmp_path, loop)

    earlier = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    earlier.mkdir(parents=True)
    for i in range(3):
        (earlier / ("2026-01-0" + str(i + 1) + "T00-00-00Z-old" + str(i) + ".json")).write_text("{}")
    assert len(list(earlier.iterdir())) == 3

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = read_log(log_path)
    order = names(calls)
    assert order.count("write_provenance") == 1, order
    wp_index = order.index("write_provenance")
    assert "license_scan" in order and "secret_scan" in order, order
    assert order.index("license_scan") < wp_index, order
    assert order.index("secret_scan") < wp_index, order
    assert order.count("write_attempt_record") == 2, order
    assert max(i for i, n in enumerate(order) if n == "write_attempt_record") < wp_index, order

    wp = calls[wp_index]
    assert wp["component_id"] == "comp-foo"
    inputs = wp["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == attempts
    assert inputs["generation_result"] == GEN_RESULT
    assert inputs["verification_report"] == VERIFICATION_REPORT
    assert inputs["license_scan_result"] == LICENSE_RESULT
    assert inputs["secret_scan_result"] == SECRET_RESULT


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    attempts = [attempt(1, "generation_failed", None, None, error_category="network")]
    loop = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": attempts,
        "generation_result": GEN_RESULT_EMPTY,
        "verification_report": None,
        "surface_report": None,
    }
    repo_root, log_path = build_repo(tmp_path, loop)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    order = names(read_log(log_path))
    assert "run_attempts" in order, order
    assert "write_provenance" not in order, order


def test_no_provenance_on_surface_failure(tmp_path):
    attempts = [attempt(1, "surface_failed", False, None)]
    loop = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": attempts,
        "generation_result": GEN_RESULT,
        "verification_report": None,
        "surface_report": SURFACE_FAIL,
    }
    repo_root, log_path = build_repo(tmp_path, loop)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    order = names(read_log(log_path))
    assert "run_attempts" in order, order
    assert "write_provenance" not in order, order
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    surface = field(result, "surface_report")
    if not isinstance(surface, dict) and hasattr(surface, "to_dict"):
        surface = surface.to_dict()
    assert surface == SURFACE_FAIL