# hotdocs-criterion: sha256:5c84715f30ac2e95c53a7e5cf9d14ba85d25be5151d6dea7ecc0a6033d50c8b4
import os
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_helper(log_path):
    return (
        "import json as _json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
        "\n"
    )


VERIFICATION_REPORT_FAIL = {
    "component_id": "comp-foo",
    "criteria": [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "old != new", "expected": 1, "actual": 2},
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

VERIFICATION_REPORT_PASS = dict(VERIFICATION_REPORT_FAIL)
VERIFICATION_REPORT_PASS["criteria"] = [
    {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
]
VERIFICATION_REPORT_PASS["requirement_results"] = {"R-FOO-001": "pass"}
VERIFICATION_REPORT_PASS["overall"] = "pass"

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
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


def _build(tmp_path, passed, with_existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    helper = _log_helper(log_path)

    # Spec corpus for comp-foo.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST be.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen foo\nThen foo\n```\n",
    )

    if with_existing:
        _write(repo_root / "gen" / "foo" / "foo.py", "old = 1")
        _write(
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
            "# old test",
        )

    gen = repo_root / "gen"

    # provenance-checker
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        helper
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    # spec-bundle-assembler
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        helper
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    report = VERIFICATION_REPORT_PASS if passed else VERIFICATION_REPORT_FAIL
    outcome = "passed" if passed else "verification_failed"
    attempt = {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": report["overall"],
        "failed_requirements": [] if passed else ["R-FOO-001"],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }

    # generation-loop
    _write(
        gen / "generation-loop" / "generation_loop.py",
        helper
        + "from pathlib import Path as _Path\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "PASSED = " + repr(passed) + "\n"
        "ATTEMPT = " + repr(attempt) + "\n"
        "GEN_RESULT = " + repr(GENERATION_RESULT) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    root = _Path(repo_root)\n"
        "    g = root / 'gen' / 'foo'\n"
        "    g.mkdir(parents=True, exist_ok=True)\n"
        "    (g / 'foo.py').write_text('new = 2', encoding='utf-8')\n"
        "    t = root / 'verification' / 'foo' / 'generated-test'\n"
        "    t.mkdir(parents=True, exist_ok=True)\n"
        "    (t / 'test_ac_foo_002.py').write_text('# new test', encoding='utf-8')\n"
        "    return {'passed': PASSED, 'stop_reason': 'passed' if PASSED else 'max_attempts',\n"
        "            'attempts': [dict(ATTEMPT)], 'generation_result': dict(GEN_RESULT),\n"
        "            'verification_report': dict(REPORT), 'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    # provenance-tracker
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        helper
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    # verifier-orchestrator
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        helper
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return dict(REPORT)\n",
    )

    # license-scanner
    _write(
        gen / "license-scanner" / "license_scanner.py",
        helper
        + "RESULT = " + repr(LICENSE_RESULT) + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return dict(RESULT)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n",
    )

    # secret-scanner
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        helper
        + "RESULT = " + repr(SECRET_RESULT) + "\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return dict(RESULT)\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = dict(RESULT)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    # provenance-writer
    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        helper
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    # spec-reviewer
    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        helper
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo_root, log_path


def _calls(log_path):
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_blocked_run_keeps_last_files_and_moves_failed_ones(tmp_path):
    repo_root, log_path = _build(tmp_path, passed=False, with_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True

    assert (repo_root / "gen" / "foo" / "foo.py").read_text(encoding="utf-8") == "old = 1"
    test_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(os.listdir(test_dir)) == ["test_ac_foo_001.py"]
    assert (test_dir / "test_ac_foo_001.py").read_text(encoding="utf-8") == "# old test"

    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text(encoding="utf-8") == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text(encoding="utf-8") == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root, log_path = _build(tmp_path, passed=False, with_existing=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text(encoding="utf-8") == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root, log_path = _build(tmp_path, passed=True, with_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text(encoding="utf-8") == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()