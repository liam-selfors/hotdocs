# hotdocs-criterion: sha256:de949b30e21e045375f22d7fedb4e4ba0949ec82396fb45ba9292e3b02c13a61
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, *args, **kwargs):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'args': [str(a) for a in args],"
    " 'kwargs': {k: str(v) for k, v in kwargs.items()}}) + '\\n')\n"
)


def _write_fake(repo_root, slug, source, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER + source
    (d / (module + ".py")).write_text(text, encoding="utf-8")


ATTEMPTS = [
    {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
     "error_category": None, "surface_ok": True, "overall": "fail",
     "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
     "reauthored_tests": []},
    {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-001"],
     "error_category": None, "surface_ok": True, "overall": "pass",
     "failed_requirements": [], "transcript_sha256": None,
     "reauthored_tests": []},
]

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m1",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 1\n"},
    "model_call_error": None,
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
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": ["foo.py:1: 1 -> 2"],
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v1",
}


def _setup(repo_root, log_path):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team-a]\n"
        "depends_on: []\n---\n\n# Foo\n",
        encoding="utf-8",
    )

    _write_fake(repo_root, "provenance-checker", (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,"
        " 'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'environment_changes': [],"
        " 'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ), log_path)

    _write_fake(repo_root, "spec-bundle-assembler", (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',"
        " 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},"
        " 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,"
        " 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',"
        " 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',"
        " 'dependency_interfaces': {}, 'testing': ''}\n"
    ), log_path)

    _write_fake(repo_root, "generation-loop", (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model, mode=mode, max_attempts=max_attempts)\n"
        "    return {'passed': True, 'stop_reason': 'passed',"
        " 'attempts': " + repr(ATTEMPTS) + ","
        " 'generation_result': " + repr(GENERATION_RESULT) + ","
        " 'verification_report': " + repr(VERIFICATION_REPORT) + ","
        " 'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root)\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},"
        " lambda bundle: {'result': 'pass', 'rationale': ''})\n"
    ), log_path)

    _write_fake(repo_root, "provenance-tracker", (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,"
        " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        " 'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,"
        " rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},"
        " 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n"
    ), log_path)

    _write_fake(repo_root, "verifier-orchestrator", (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
    ), log_path)

    _write_fake(repo_root, "license-scanner", (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ), log_path)

    _write_fake(repo_root, "secret-scanner", (
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', repo_root)\n"
        "    r = dict(" + repr(SECRET_RESULT) + ")\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ), log_path)

    _write_fake(repo_root, "provenance-writer", (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n"
    ), log_path)

    _write_fake(repo_root, "spec-reviewer", (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', repo_root)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],"
        " 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_003a_loop_attempts_passed_through(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _calls(log_path)
    run_attempts_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert len(run_attempts_calls) == 1

    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None

    attempts = field(result, "attempts")
    assert list(attempts) == ATTEMPTS
    assert len(attempts) == 2
    assert attempts[0]["number"] == 1
    assert attempts[0]["outcome"] == "verification_failed"
    assert attempts[1]["number"] == 2
    assert attempts[1]["outcome"] == "passed"

    verification = field(result, "verification")
    assert field(verification, "overall") == "pass"