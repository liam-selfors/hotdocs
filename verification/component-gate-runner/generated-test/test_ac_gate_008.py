# hotdocs-criterion: sha256:3524b80efcbc1807ee429a23017bbbaf879f8185bdee344e13d1b9f7586b409a
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-g1",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "g1 cut off"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

G2 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-g2",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "def run():\n    return 2\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

R2 = {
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
    "marker": "R2",
}

ATTEMPT1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "truncated_response", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

ATTEMPT2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}


LOG_HELPER = (
    "import json\n"
    "def _log(log_path, fn, **kw):\n"
    "    rec = {'fn': fn}\n"
    "    rec.update(kw)\n"
    "    with open(log_path, 'a') as f:\n"
    "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
)


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def build_repo(tmp_path, attempts_calls, tracker_raises):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = str(tmp_path / "calls.log")
    L = "LOG = " + repr(log_path) + "\n"

    write_module(repo_root, "provenance-checker",
        LOG_HELPER + L +
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log(LOG, 'current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log(LOG, 'current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log(LOG, 'check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log(LOG, 'check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )

    write_module(repo_root, "spec-reviewer",
        LOG_HELPER + L +
        "def open_contradictions(component_id, repo_root):\n"
        "    _log(LOG, 'open_contradictions')\n"
        "    return []\n"
    )

    write_module(repo_root, "spec-bundle-assembler",
        LOG_HELPER + L +
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log(LOG, 'assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise AssertionError('not expected')\n"
    )

    calls_src = ""
    for attempt, gen, rep in attempts_calls:
        calls_src += "    on_attempt(" + repr(attempt) + ", " + repr(gen) + ", " + repr(rep) + ")\n"
    last_attempt, last_gen, last_rep = attempts_calls[-1]
    attempt_list = [a for a, _, _ in attempts_calls]
    write_module(repo_root, "generation-loop",
        LOG_HELPER + L +
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log(LOG, 'make_closures')\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None}, lambda bundle: {'result': 'pass'})\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log(LOG, 'run_attempts')\n"
        + calls_src +
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': " + repr(attempt_list) + ",\n"
        "            'generation_result': " + repr(last_gen) + ",\n"
        "            'verification_report': " + repr(last_rep) + ",\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
    )

    if tracker_raises:
        tracker_body = "    raise RuntimeError('attempt record write failed')\n"
    else:
        tracker_body = (
            "    return {'attempt_id': '2026-01-01T00:00:00Z-abc', 'component_id': component_id,\n"
            "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
            "            'generation': generation_result, 'verification': verification_report}\n"
        )
    write_module(repo_root, "provenance-tracker",
        LOG_HELPER + L +
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log(LOG, 'write_attempt_record', component_id=component_id,\n"
        "         generation_result=generation_result, verification_report=verification_report,\n"
        "         spec_bundle_hash=spec_bundle_hash)\n"
        + tracker_body +
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    raise AssertionError('not expected')\n"
    )

    write_module(repo_root, "verifier-orchestrator",
        LOG_HELPER + L +
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log(LOG, 'verify')\n"
        "    return " + repr(R2) + "\n"
    )

    write_module(repo_root, "license-scanner",
        LOG_HELPER + L +
        "def scan(component_id, repo_root):\n"
        "    _log(LOG, 'license_scan')\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n"
    )

    write_module(repo_root, "secret-scanner",
        LOG_HELPER + L +
        "def scan(repo_root):\n"
        "    _log(LOG, 'secret_scan')\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(dict(SECRET, scope="precommit")) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )

    write_module(repo_root, "provenance-writer",
        LOG_HELPER + L +
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log(LOG, 'write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log(LOG, 'write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )

    return repo_root, Path(log_path)


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_write_attempt_record_called_once_per_attempt(tmp_path):
    repo_root, log_path = build_repo(
        tmp_path,
        [(ATTEMPT1, G1, None), (ATTEMPT2, G2, R2)],
        tracker_raises=False,
    )

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m0")

    records = [r for r in read_log(log_path) if r["fn"] == "write_attempt_record"]
    assert len(records) == 2

    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == G1
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"

    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == G2
    assert second["verification_report"] == R2
    assert second["spec_bundle_hash"] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root, log_path = build_repo(
        tmp_path,
        [(dict(ATTEMPT2, number=1), G2, R2)],
        tracker_raises=True,
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m0")

    records = [r for r in read_log(log_path) if r["fn"] == "write_attempt_record"]
    assert len(records) == 1
    assert field(result, "blocked") is False