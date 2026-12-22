# hotdocs-criterion: sha256:fee9a3acaaa6f136b0668a4b93c3e8f5e03f1830b49a751b4f4bcec925370a88
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "from types import SimpleNamespace\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + chr(10))\n"
    )


PROVENANCE_CHECKER = '''
def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key")
    return None

def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key")
    return SimpleNamespace(
        spec_bundle_hash="sha256:abc",
        spec_bundle_parts={"spec": "sha256:aa", "dependency_code": "sha256:bb"},
        gate_versions={
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        },
        assets=[{"kind": "python", "path": ".", "definition_sha256": None,
                 "adapter_sha256": "sha256:cc", "versions": {"python": "3.12.4"},
                 "lockfile_sha256": None}],
        drivers=[],
    )

def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance")
    return {"hit": False, "reason": "no manifest", "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": []}

def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance")
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass

def assemble(component_id, repo_root, mode="cold"):
    _log("assemble")
    return {"component_id": component_id, "spec_bundle_hash": "sha256:abc",
            "spec": "s", "interface": "i", "constraints": "", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None,
            "spec_bundle_parts": {"spec": "sha256:aa", "dependency_code": "sha256:bb"}}

def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion")
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": ""}
'''

GENERATION_LOOP_BODY = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

def _report(overall):
    result = "pass" if overall == "pass" else "fail"
    crit = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": result}
    if result == "fail":
        crit["failure_origin"] = "implementation"
        crit["failure_detail"] = {"message": "m", "expected": 1, "actual": 2}
    return {"component_id": "comp-foo", "criteria": [crit],
            "requirement_results": {"R-FOO-001": result},
            "interface_drift": False, "interface_drift_findings": [],
            "mutation_score": None, "mutation_error": None, "mutation_threshold": None,
            "mutation_mutants": None, "mutation_killed": None, "mutation_survivors": [],
            "assets": [], "drivers": [], "overall": overall}

def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures")
    def test_author(bundle):
        return {"model_call_error": None, "file": None}
    def judge(bundle):
        return {"result": "pass", "rationale": None}
    return (test_author, judge)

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
    attempt = {"number": 1, "outcome": outcome, "retry_feedback": [], "error_category": None,
               "surface_ok": True, "overall": overall,
               "failed_requirements": [] if PASSED else ["R-FOO-001"],
               "transcript_sha256": None, "reauthored_tests": []}
    generation_result = {"component_id": component_id, "spec_bundle_hash": "sha256:abc",
                         "model": model, "prompt_version": "v1", "cache_hit": False,
                         "files": {"foo.py": "new = 2"}, "model_call_error": None,
                         "refused": None, "retry_feedback": retry_feedback, "mode": "single",
                         "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                         "isolation": None}
    return {"passed": PASSED, "stop_reason": "passed" if PASSED else "max_attempts",
            "attempts": [attempt], "generation_result": generation_result,
            "verification_report": _report(overall),
            "surface_report": {"ok": True, "findings": []}}
'''

PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record")
    return {"attempt_id": "2026-01-01T00:00:00Z-a1b2c3", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}

def last_requirement_failures(component_id, repo_root):
    return []

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify")
    return {"component_id": component_id, "criteria": [], "requirement_results": {},
            "interface_drift": False, "interface_drift_findings": [],
            "mutation_score": None, "mutation_error": None, "mutation_threshold": None,
            "mutation_mutants": None, "mutation_killed": None, "mutation_survivors": [],
            "assets": [], "drivers": [], "overall": "pass"}
'''

LICENSE_SCANNER = '''
def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"

def scan(component_id, repo_root):
    _log("license_scan")
    return {"component_id": component_id,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False, "reason": "no-reference-corpus", "similarity_score": None,
            "block_threshold": None, "blocked": False, "matches": [], "notified": False,
            "notification_delivery_error": None, "cache_hit": False}
'''

SECRET_SCANNER = '''
def _result(scope):
    return {"scope": scope, "gate_version": "secret_scanner@0.0.0", "flagged": False,
            "matches": [], "allowed": [], "digests": [], "unused_allowlist_entries": [],
            "notified": False, "notification_delivery_error": None, "cache_hit": False}

def gate_version(repo_root):
    return "secret_scanner@0.0.0"

def scan(repo_root):
    _log("secret_scan")
    return _result("full")

def scan_files(paths, repo_root=None):
    return _result("precommit")

def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''
class InvalidSealedInputError(Exception):
    pass

class MissingInputError(Exception):
    pass

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance")
    return None

def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance")
    return None
'''

SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions")
    return []

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [],
            "degraded": False}

def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge

def main(argv=None):
    return 0
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _write_spec_fixture(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\nA fixture component.\n",
    )
    for n in ("001", "002"):
        _write(
            comp / "requirements" / ("R-FOO-" + n + ".md"),
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** — foo MUST do thing " + n + ".\n",
        )
        _write(
            comp / "acceptance" / ("AC-FOO-" + n + ".md"),
            "# AC-FOO-" + n + "\n\n"
            "Covers: R-FOO-" + n + "\n"
            "Kind: generated-test\n\n"
            "```gherkin\n"
            "Given foo\n"
            "When it runs\n"
            "Then thing " + n + " happens\n"
            "```\n",
        )


def _setup(tmp_path, passed, pre_existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    header = _header(log)
    gen = repo_root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", header + PROVENANCE_CHECKER)
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + SPEC_BUNDLE_ASSEMBLER)
    _write(
        gen / "generation-loop" / "generation_loop.py",
        header + "PASSED = " + repr(passed) + "\n" + GENERATION_LOOP_BODY,
    )
    _write(gen / "provenance-tracker" / "provenance_tracker.py", header + PROVENANCE_TRACKER)
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", header + VERIFIER_ORCHESTRATOR)
    _write(gen / "license-scanner" / "license_scanner.py", header + LICENSE_SCANNER)
    _write(gen / "secret-scanner" / "secret_scanner.py", header + SECRET_SCANNER)
    _write(gen / "provenance-writer" / "provenance_writer.py", header + PROVENANCE_WRITER)
    _write(gen / "spec-reviewer" / "spec_reviewer.py", header + SPEC_REVIEWER)
    _write_spec_fixture(repo_root)
    if pre_existing:
        _write(gen / "foo" / "foo.py", "old = 1")
        _write(
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
            "# old test",
        )
    return repo_root, log


def _calls(log):
    if not log.exists():
        return []
    return [line for line in log.read_text().splitlines() if line]


def test_blocked_run_keeps_last_verified_files_and_moves_failed_ones(tmp_path):
    repo_root, log = _setup(tmp_path, passed=False, pre_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log)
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
    repo_root, log = _setup(tmp_path, passed=False, pre_existing=False)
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
    repo_root, log = _setup(tmp_path, passed=True, pre_existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in _calls(log)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()