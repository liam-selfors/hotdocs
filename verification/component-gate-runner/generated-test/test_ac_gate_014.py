# hotdocs-criterion: sha256:5171457b2ac67aee5354b1593f29e3038c4602feefae35cd9593ffb6b887691d
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE_TAIL = '''
import json
from pathlib import Path


def _log(name, *args):
    with open(LOG, "a") as f:
        f.write(json.dumps({"name": name, "args": [repr(a) for a in args]}) + "\\n")


def _v(component_id, overall):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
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


def _s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
'''

PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:h"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@1"}
        self.assets = []
        self.drivers = []
        self.indirect_code = {}
        self.testing_hash = "sha256:e"


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id)
    return {
        "hit": False, "sealed": False, "reason": "not_sealed",
        "verification_report": None, "license_scan": None, "secret_scan": None,
        "owners": None, "source_hash": None, "written_at": None,
    }
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id)
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:h",
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id, criterion_id)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "", "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id)
    return {}
'''

GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id)
    root = Path(repo_root)
    g = root / "gen" / "foo"
    g.mkdir(parents=True, exist_ok=True)
    (g / "foo.py").write_text("new = 2")
    t = root / "verification" / "foo" / "generated-test"
    t.mkdir(parents=True, exist_ok=True)
    (t / "test_ac_foo_002.py").write_text("# new test")
    outcome = "passed" if PASSED else "verification_failed"
    overall = "pass" if PASSED else "fail"
    return {
        "passed": PASSED,
        "stop_reason": "passed" if PASSED else "max_attempts",
        "attempts": [{
            "number": 1, "outcome": outcome, "retry_feedback": [],
            "error_category": None, "surface_ok": True, "overall": overall,
            "failed_requirements": [], "transcript_sha256": None,
            "reauthored_tests": [],
        }],
        "generation_result": {
            "component_id": component_id, "spec_bundle_hash": "sha256:h",
            "model": "m", "prompt_version": "v1", "cache_hit": False,
            "files": {"foo.py": "new = 2"}, "model_call_error": None,
            "refused": None, "retry_feedback": None, "mode": "single",
            "transcript_sha256": None, "turns": 1, "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _v(component_id, overall),
        "surface_report": {"ok": True, "findings": []},
    }
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
        "generation": {}, "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id)
    return []
'''

VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id)
    return _v(component_id, "pass")
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id)
    return _l(component_id)


def gate_version(repo_root):
    return "ls@1"
'''

SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan")
    return _s()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _s()


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id)
    return {}
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [],
            "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''


def write_stand_ins(repo_root, log, passed):
    prelude = "LOG = " + repr(str(log)) + "\n" + "PASSED = " + repr(passed) + "\n" + PRELUDE_TAIL
    modules = {
        ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
        ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
        ("generation-loop", "generation_loop"): GENERATION_LOOP,
        ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
        ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
        ("license-scanner", "license_scanner"): LICENSE_SCANNER,
        ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
        ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
        ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
    }
    for (slug, module), body in modules.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(prelude + body)


def build(tmp_path, passed, existing):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_stand_ins(repo_root, log, passed)
    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    if existing:
        g = repo_root / "gen" / "foo"
        g.mkdir(parents=True)
        (g / "foo.py").write_text("old = 1")
        t = repo_root / "verification" / "foo" / "generated-test"
        t.mkdir(parents=True)
        (t / "test_ac_foo_001.py").write_text("# old test")
    return repo_root, log


def call_names(log):
    if not log.exists():
        return []
    return [json.loads(line)["name"] for line in log.read_text().splitlines() if line.strip()]


def test_blocked_run_restores_last_verified_files(tmp_path):
    repo_root, log = build(tmp_path, passed=False, existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in call_names(log)
    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "old = 1"
    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    assert sorted(p.name for p in tests_dir.iterdir()) == ["test_ac_foo_001.py"]
    assert (tests_dir / "test_ac_foo_001.py").read_text() == "# old test"
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text() == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root, log = build(tmp_path, passed=False, existing=False)
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in call_names(log)
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text() == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root, log = build(tmp_path, passed=True, existing=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert "run_attempts" in call_names(log)
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text() == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()