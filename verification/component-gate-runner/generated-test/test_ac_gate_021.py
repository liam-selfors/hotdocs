# hotdocs-criterion: sha256:1012ee9ad5874e75fe44a85b48c545da862c2bbbc50c22463f1b111524239e85
import json
import os
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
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

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:" + "a" * 64,
    "model": "m",
    "prompt_version": "v9",
    "cache_hit": False,
    "files": {"foo.py": "x = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [{"number": 1, "outcome": "passed"}],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v9",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {
        "mode": "agentic",
        "generator_version": "g@1",
        "transcript_sha256": None,
        "turns": 4,
        "tool_calls": 7,
        "isolation": "seatbelt",
    },
}


def _header(log_path):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "def _tests_present(repo_root):\n"
        "    t = os.path.join(str(repo_root), 'verification', 'foo', 'generated-test')\n"
        "    return {\n"
        "        '001': os.path.exists(os.path.join(t, 'test_ac_foo_001.py')),\n"
        "        '002': os.path.exists(os.path.join(t, 'test_ac_foo_002.py')),\n"
        "    }\n"
    )


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    h = _header(log_path)

    # committed manifest
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(MANIFEST))

    # criteria
    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text("# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n")
    (acc / "AC-FOO-002.md").write_text("# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n")

    # generated tests
    t = repo_root / "verification" / "foo" / "generated-test"
    t.mkdir(parents=True)
    (t / "test_ac_foo_001.py").write_text("x = 1")
    (t / "test_ac_foo_002.py").write_text("x = 1")

    _write(repo_root, "provenance-checker", "provenance_checker", h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "a" * 64) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key'})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance'})\n"
        "    return " + repr(check_result) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'fn': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr("sha256:" + "a" * 64) + ",\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'fn': 'assemble_criterion'})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", "generation_loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset',\n"
        "    'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    entry = {'fn': 'run_attempts'}\n"
        "    entry.update(_tests_present(repo_root))\n"
        "    _log(entry)\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'fn': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    entry = {'fn': 'verify'}\n"
        "    entry.update(_tests_present(repo_root))\n"
        "    _log(entry)\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log({'fn': 'license_scan'})\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", h + (
        "def scan(repo_root):\n"
        "    _log({'fn': 'secret_scan'})\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_sealed_provenance'})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log({'fn': 'code_files'})\n"
        "    return {}\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'fn': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", h + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'fn': 'open_contradictions'})\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    return repo_root, log_path


def _calls(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _miss(reason, code_changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": code_changes,
    }


def test_tests_differ_removes_changed_test_and_reverifies(tmp_path):
    repo_root, log_path = _build(tmp_path, _miss("tests differ", [T + "test_ac_foo_002.py"]))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert len(verify_calls) >= 1
    assert verify_calls[0]["002"] is False
    assert verify_calls[0]["001"] is True
    assert not any(c["fn"] == "run_attempts" for c in calls)
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True
    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()


def test_records_differ_with_no_code_changes_reverifies(tmp_path):
    repo_root, log_path = _build(tmp_path, _miss("records differ", []))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert not any(c["fn"] == "run_attempts" for c in calls)
    assert field(result, "reverified") is True
    assert list(field(result, "removed_tests")) == []


def test_code_change_under_gen_is_not_reverified(tmp_path):
    repo_root, log_path = _build(
        tmp_path,
        _miss("spec_bundle_hash differs", ["gen/foo/foo.py", T + "test_ac_foo_001.py"]),
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert not any(c["fn"] == "verify" for c in calls)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(run_calls) == 1
    assert run_calls[0]["001"] is False
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False