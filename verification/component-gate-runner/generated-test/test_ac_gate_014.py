# hotdocs-criterion: sha256:a340faee24ece95068dfb1afc236b72f685620c8bd1309ee26b19623e49467ee
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(name + '\\n')\n"
        "\n"
    )


_PROVENANCE_CHECKER = '''
class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:abc123"
        self.spec_bundle_parts = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = []
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key")
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key")
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance")
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance")
    return {
        "hit": False, "sealed": False, "reason": "not_sealed",
        "verification_report": None, "license_scan": None, "secret_scan": None,
        "owners": None, "source_hash": None, "written_at": None,
    }
'''

_ASSEMBLER = '''
def assemble(component_id, repo_root, mode="cold"):
    _log("assemble")
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc123",
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:aa", "dependency_code": "sha256:bb"},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion")
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "",
    }
'''

_REPORT_FN = '''
def _report(overall):
    result = "pass" if overall == "pass" else "fail"
    crit = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": result}
    if result == "fail":
        crit["failure_detail"] = {"message": "boom", "expected": 1, "actual": 2}
        crit["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [crit],
        "requirement_results": {"R-FOO-002": result},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }
'''

_LOOP_BODY = '''
def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures")
    def test_author(bundle):
        return {"model_call_error": None, "file": None}
    def judge(bundle):
        return {"result": "pass", "rationale": ""}
    return (test_author, judge)


RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts")
    root = Path(repo_root)
    g = root / "gen" / "foo"
    g.mkdir(parents=True, exist_ok=True)
    (g / "foo.py").write_text("new = 2")
    t = root / "verification" / "foo" / "generated-test"
    t.mkdir(parents=True, exist_ok=True)
    (t / "test_ac_foo_002.py").write_text("# new test")
    overall = "pass" if PASSED else "fail"
    outcome = "passed" if PASSED else "verification_failed"
    generation_result = {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc123",
        "model": model,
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
    attempt = {
        "number": 1, "outcome": outcome, "retry_feedback": [],
        "error_category": None, "surface_ok": True, "overall": overall,
        "failed_requirements": [] if PASSED else ["R-FOO-002"],
        "transcript_sha256": None, "reauthored_tests": [],
    }
    return {
        "passed": PASSED,
        "stop_reason": "passed" if PASSED else "max_attempts",
        "attempts": [attempt],
        "generation_result": generation_result,
        "verification_report": _report(overall),
        "surface_report": {"ok": True, "findings": []},
    }
'''

_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record")
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
        "generation": {}, "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures")
    return []
'''

_VERIFIER = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify")
    return _report("pass")
'''

_LICENSE = '''
def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"


def scan(component_id, repo_root):
    _log("license_scan")
    return {
        "component_id": component_id,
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
'''

_SECRET = '''
def gate_version(repo_root):
    return "secret_scanner@0.0.0"


def scan(repo_root):
    _log("secret_scan")
    return {
        "scope": "full",
        "gate_version": "secret_scanner@0.0.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def scan_files(paths, repo_root=None):
    return scan(repo_root)


def gate_version_unused():
    return None


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance")
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance")
    return None
'''

_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions")
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''


def _write_fakes(repo_root, log_path, passed):
    header = _header(log_path)
    fakes = {
        ("provenance-checker", "provenance_checker"): header + _PROVENANCE_CHECKER,
        ("spec-bundle-assembler", "spec_bundle_assembler"): header + _ASSEMBLER,
        ("generation-loop", "generation_loop"): header
        + "PASSED = " + repr(bool(passed)) + "\n"
        + _REPORT_FN + _LOOP_BODY,
        ("provenance-tracker", "provenance_tracker"): header + _TRACKER,
        ("verifier-orchestrator", "verifier_orchestrator"): header + _REPORT_FN + _VERIFIER,
        ("license-scanner", "license_scanner"): header + _LICENSE,
        ("secret-scanner", "secret_scanner"): header + _SECRET,
        ("provenance-writer", "provenance_writer"): header + _WRITER,
        ("spec-reviewer", "spec_reviewer"): header + _REVIEWER,
    }
    for (slug, module), source in fakes.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(source)


def _write_existing(repo_root):
    g = repo_root / "gen" / "foo"
    g.mkdir(parents=True, exist_ok=True)
    (g / "foo.py").write_text("old = 1")
    t = repo_root / "verification" / "foo" / "generated-test"
    t.mkdir(parents=True, exist_ok=True)
    (t / "test_ac_foo_001.py").write_text("# old test")


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line]


def test_blocked_run_restores_previous_files_and_keeps_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=False)
    _write_existing(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "test-model")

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


def test_blocked_run_removes_directories_that_did_not_exist_before(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "test-model")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path, passed=True)
    _write_existing(repo_root)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "test-model")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()