# hotdocs-criterion: sha256:95d78864773661d3ddfb1b7a5d19b11a0f3b306478cb646d5dfd01968ed557a0
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SBH = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SBH,
    "model": "m1",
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

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
        }
    ],
    "requirement_results": {"R-FOO-001": "fail"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "fail",
}

ATTEMPTS = [
    {
        "number": 1,
        "outcome": "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "fail",
        "failed_requirements": ["R-FOO-001"],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
]

SURFACE_REPORT = {"ok": True, "findings": []}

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

PROV_CHECK_MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SBH,
    "spec": "spec",
    "interface": "interface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": SPEC_BUNDLE_PARTS,
}


def _log_header(log_path):
    return (
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _install_fakes(repo_root, log_path, passed):
    gen = repo_root / "gen"
    header = _log_header(log_path)

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        header
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SBH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, d=None):\n"
        "        return getattr(self, k, d)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr(PROV_CHECK_MISS) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        header
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        header
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return " + repr(SPEC_BUNDLE) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        header
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    root = Path(repo_root)\n"
        "    g = root / 'gen' / 'foo'\n"
        "    g.mkdir(parents=True, exist_ok=True)\n"
        "    (g / 'foo.py').write_text('new = 2')\n"
        "    v = root / 'verification' / 'foo' / 'generated-test'\n"
        "    v.mkdir(parents=True, exist_ok=True)\n"
        "    (v / 'test_ac_foo_002.py').write_text('# new test')\n"
        "    return {\n"
        "        'passed': " + repr(bool(passed)) + ",\n"
        "        'stop_reason': " + repr("passed" if passed else "max_attempts") + ",\n"
        "        'attempts': " + repr(ATTEMPTS) + ",\n"
        "        'generation_result': " + repr(GEN_RESULT) + ",\n"
        "        'verification_report': " + repr(VERIFICATION_REPORT) + ",\n"
        "        'surface_report': " + repr(SURFACE_REPORT) + ",\n"
        "    }\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        header
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        header
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    r = " + repr(SECRET_RESULT) + "\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        header
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n",
    )


def _setup(tmp_path, passed, with_existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    _install_fakes(repo_root, log_path, passed)
    if with_existing:
        _write(repo_root / "gen" / "foo" / "foo.py", "old = 1")
        _write(
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
            "# old test",
        )
    return repo_root, log_path


def _calls(log_path):
    return [line for line in log_path.read_text().splitlines() if line]


def test_blocked_run_keeps_last_files_and_moves_failed_ones(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=False, with_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True

    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in test_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (test_dir / "test_ac_foo_001.py").read_text() == "# old test"

    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=False, with_existing=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_dir(tmp_path):
    repo_root, log_path = _setup(tmp_path, passed=True, with_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()