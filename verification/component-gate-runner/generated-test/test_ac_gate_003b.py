# hotdocs-criterion: sha256:b92e68dfb7257e664578f7e25627de64c2a3c50f0bef4028fa502416f3bddf8e
"""AC-GATE-003b: without retry_feedback, run_attempts is called exactly once
with retry_feedback None and max_attempts 3, and a failed loop whose last
attempt is "verification_failed" blocks with that reason (R-GATE-003)."""

import json
from pathlib import Path

import component_gate_runner


COMMON = '''
import json


def _log(name, **kw):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"name": name, "args": kw}, default=repr) + "\\n")


def _v(component_id, overall="pass", criteria=None):
    return {
        "component_id": component_id,
        "criteria": list(criteria or []),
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

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id)
    return {
        "spec_bundle_hash": "sha256:h",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id)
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
    _log("check_sealed_provenance", component_id=component_id)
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
    _log("assemble", component_id=component_id, mode=mode)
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
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "", "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id=component_id)
    return {}
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def _attempt(number):
    return {
        "number": number,
        "outcome": "verification_failed",
        "retry_feedback": [] if number == 1 else ["R-FOO-001"],
        "error_category": None,
        "surface_ok": True,
        "overall": "fail",
        "failed_requirements": ["R-FOO-001"],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts", component_id=component_id, model=model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,
         allow_unisolated_exec=allow_unisolated_exec)
    failing = {
        "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "fail",
        "failure_detail": {"message": "x equals 2 failed", "expected": 2, "actual": 1},
        "failure_origin": "implementation",
    }
    return {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt(1), _attempt(2), _attempt(3)],
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _v(component_id, "fail", [failing]),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id=component_id, mutate=mutate)
    return _v(component_id)
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id)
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
    r = _s()
    r["scope"] = "precommit"
    return r


def gate_version(repo_root):
    return "ss@1"


class AllowlistInvalidError(Exception):
    pass


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

class MissingInputError(Exception):
    pass


class InvalidSealedInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id=component_id)
    return {}
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, spec_bundle_hash=spec_bundle_hash)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id=component_id)
    return []
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

FAKES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fakes(repo_root, log_path):
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = "LOG = " + repr(str(log_path)) + "\n" + COMMON + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_003b_run_attempts_called_once_without_retry_feedback(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    run_calls = [c for c in calls if c["name"] == "run_attempts"]
    assert len(run_calls) == 1, calls
    args = run_calls[0]["args"]
    assert args["retry_feedback"] is None
    assert args["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"