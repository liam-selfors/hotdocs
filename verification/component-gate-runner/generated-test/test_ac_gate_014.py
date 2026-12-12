# hotdocs-criterion: sha256:a880624bea8747c3cb34cafeaa38244e4b8eeb77f5f1ec602972ffc1c74bcbc1
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:" + "a" * 64
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}
SPEC_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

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


def _report(passed):
    if passed:
        criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                     "result": "pass"}
    else:
        criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                     "result": "fail",
                     "failure_detail": {"message": "value equals 1 failed",
                                        "expected": 1, "actual": 2},
                     "failure_origin": "implementation"}
    return {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": "pass" if passed else "fail"},
        "interface_drift": False,
        "mutation_score": 1.0 if passed else None,
        "mutation_error": None,
        "mutation_threshold": 0.8 if passed else None,
        "mutation_mutants": 1 if passed else None,
        "mutation_killed": 1 if passed else None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass" if passed else "fail",
    }


def _attempt(passed):
    return {
        "number": 1,
        "outcome": "passed" if passed else "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "pass" if passed else "fail",
        "failed_requirements": [] if passed else ["R-FOO-001"],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m",
    "prompt_version": "v11",
    "cache_hit": False,
    "files": {"foo.py": "new = 2"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _log_fn(log):
    return (
        "import json as _json\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(" + repr(str(log)) + ", 'a') as fh:\n"
        "        fh.write(_json.dumps({'call': name, 'args': [repr(a) for a in args],"
        " 'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )


def _write_fakes(repo_root, log, passed):
    gen = repo_root / "gen"
    header = _log_fn(log)

    _write(gen / "provenance-checker" / "provenance_checker.py", header + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,"
        " spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',"
        " 'verification_report': None, 'license_scan': None, 'secret_scan': None,"
        " 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(gen / "spec-reviewer" / "spec_reviewer.py", header + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
    ))

    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ","
        " 'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},"
        " 'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',"
        " 'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,"
        " 'covers': '', 'criterion_text': '', 'requirement_text': '', 'interface': '',"
        " 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(gen / "generation-loop" / "generation_loop.py", header + (
        "from pathlib import Path as _Path\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',"
        " 'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',"
        " max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,"
        " allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id)\n"
        "    root = _Path(repo_root)\n"
        "    p = root / 'gen' / 'foo' / 'foo.py'\n"
        "    p.parent.mkdir(parents=True, exist_ok=True)\n"
        "    p.write_text('new = 2')\n"
        "    t = root / 'verification' / 'foo' / 'generated-test' / 'test_ac_foo_002.py'\n"
        "    t.parent.mkdir(parents=True, exist_ok=True)\n"
        "    t.write_text('# new test')\n"
        "    return {'passed': " + repr(passed) + ","
        " 'stop_reason': " + repr("passed" if passed else "max_attempts") + ","
        " 'attempts': [" + repr(_attempt(passed)) + "],"
        " 'generation_result': " + repr(GEN_RESULT) + ","
        " 'verification_report': " + repr(_report(passed)) + ","
        " 'surface_report': {'ok': True, 'findings': []}}\n"
    ))

    _write(gen / "provenance-tracker" / "provenance_tracker.py", header + (
        "def write_attempt_record(component_id, generation_result, verification_report,"
        " spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,"
        " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        " 'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},"
        " 'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id)\n"
        "    return []\n"
    ))

    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", header + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(_report(passed)) + "\n"
    ))

    _write(gen / "license-scanner" / "license_scanner.py", header + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    ))

    _write(gen / "secret-scanner" / "secret_scanner.py", header + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
    ))

    _write(gen / "provenance-writer" / "provenance_writer.py", header + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
    ))


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line)["call"] for line in log.read_text().splitlines() if line.strip()]


def _seed_existing(repo_root):
    _write(repo_root / "gen" / "foo" / "foo.py", "old = 1")
    _write(repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
           "# old test")


def test_blocked_run_restores_previous_files_and_keeps_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _write_fakes(repo_root, log, passed=False)
    _seed_existing(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log)
    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in test_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (test_dir / "test_ac_foo_001.py").read_text() == "# old test"
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (failed / "verification" / "generated-test" / "test_ac_foo_002.py").read_text() \
        == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _write_fakes(repo_root, log, passed=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _write_fakes(repo_root, log, passed=True)
    _seed_existing(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()