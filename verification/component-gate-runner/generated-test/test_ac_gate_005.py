# hotdocs-criterion: sha256:44a208d38348c8934aeea931da77cbd0b40b0186aeb9f0deb1b49105ce4442d2
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
def _log(name, **kw):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"call": name, "args": kw}, default=str, sort_keys=True) + "\\n")


def _V(component_id):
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
        "overall": "pass",
    }


def _L(component_id):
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


def _S():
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


CHECKER = '''
import types


def current_sealed_key(component_id, repo_root):
    _log("provenance_checker.current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("provenance_checker.current_provenance_key", component_id=component_id, repo_root=repo_root)
    return types.SimpleNamespace(
        spec_bundle_hash="sha256:h",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={"verifier": "v@1"},
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash="sha256:e",
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("provenance_checker.check_provenance", component_id=component_id,
         spec_bundle_hash=spec_bundle_hash, gate_versions=gate_versions,
         repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    if HIT:
        return {
            "hit": True,
            "reason": None,
            "verification_report": _V(component_id),
            "license_scan": _L(component_id),
            "secret_scan": _S(),
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
            "notes": [],
        }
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
    _log("provenance_checker.check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": "pass"},
        "license_scan": None,
        "secret_scan": None,
        "owners": ["pipeline-team"],
        "source_hash": "sha256:k",
        "written_at": "2026-01-01T00:00:00Z",
    }
'''


ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("spec_bundle_assembler.assemble", component_id=component_id, repo_root=repo_root, mode=mode)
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
    _log("spec_bundle_assembler.assemble_criterion", component_id=component_id,
         criterion_id=criterion_id, repo_root=repo_root)
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("spec_bundle_assembler.criterion_headers", component_id=component_id, repo_root=repo_root)
    return {}
'''


LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("generation_loop.run_attempts", component_id=component_id, repo_root=repo_root,
         model=model, mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
         seed=seed, allow_unisolated_exec=allow_unisolated_exec)
    return {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [
            {"number": 1, "outcome": "generation_failed", "retry_feedback": [],
             "error_category": "truncated_response", "surface_ok": None, "overall": None,
             "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": []},
        ],
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "truncated_response", "message": "cut off"},
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": None,
        "surface_report": None,
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("generation_loop.make_closures", model=model, seed=seed, repo_root=repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("provenance_tracker.write_attempt_record", component_id=component_id,
         spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": generation_result,
        "verification": verification_report,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _log("provenance_tracker.check_readiness", repo_root=repo_root)
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("provenance_tracker.last_requirement_failures", component_id=component_id, repo_root=repo_root)
    return []
'''


VERIFIER = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verifier_orchestrator.verify", component_id=component_id, repo_root=repo_root, mutate=mutate)
    return _V(component_id)
'''


LICENSE = '''
def scan(component_id, repo_root):
    _log("license_scanner.scan", component_id=component_id, repo_root=repo_root)
    return _L(component_id)


def gate_version(repo_root):
    _log("license_scanner.gate_version", repo_root=repo_root)
    return "ls@1"
'''


SECRET = '''
def scan(repo_root):
    _log("secret_scanner.scan", repo_root=repo_root)
    return _S()


def scan_files(paths, repo_root=None):
    _log("secret_scanner.scan_files", repo_root=repo_root)
    result = _S()
    result["scope"] = "precommit"
    return result


def gate_version(repo_root):
    _log("secret_scanner.gate_version", repo_root=repo_root)
    return "ss@1"


class AllowlistInvalidError(Exception):
    pass


def propose(repo_root):
    _log("secret_scanner.propose", repo_root=repo_root)
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


WRITER = '''
class MissingInputError(Exception):
    pass


class InvalidSealedInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("provenance_writer.write_provenance", component_id=component_id, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("provenance_writer.write_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return None


def code_files(component_id, repo_root):
    _log("provenance_writer.code_files", component_id=component_id, repo_root=repo_root)
    return {}
'''


REVIEWER = '''
def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("spec_reviewer.check", repo_root=repo_root)
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def open_contradictions(component_id, repo_root):
    _log("spec_reviewer.open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def main(argv=None):
    return 0
'''


MODULES = {
    ("provenance-checker", "provenance_checker"): CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): ASSEMBLER,
    ("generation-loop", "generation_loop"): LOOP,
    ("provenance-tracker", "provenance_tracker"): TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER,
    ("license-scanner", "license_scanner"): LICENSE,
    ("secret-scanner", "secret_scanner"): SECRET,
    ("provenance-writer", "provenance_writer"): WRITER,
    ("spec-reviewer", "spec_reviewer"): REVIEWER,
}


def write_stand_ins(repo_root, log_path, hit):
    for (slug, module), body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = (
            "import json\n"
            + "LOG = " + repr(str(log_path)) + "\n"
            + "HIT = " + repr(bool(hit)) + "\n"
            + COMMON
            + body
        )
        (d / (module + ".py")).write_text(source, encoding="utf-8")


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def expected_license(component_id):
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


def expected_secret():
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


def test_miss_with_generation_failed_runs_both_scans(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_stand_ins(repo_root, log_path, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c["call"] for c in calls]
    assert "generation_loop.run_attempts" in names

    license_calls = [c for c in calls if c["call"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["call"] == "secret_scanner.scan"]
    assert len(license_calls) == 1, names
    assert len(secret_calls) == 1, names
    assert license_calls[0]["args"]["component_id"] == "comp-foo"
    assert license_calls[0]["args"]["repo_root"] == str(repo_root)
    assert secret_calls[0]["args"]["repo_root"] == str(repo_root)

    assert field(result, "provenance_hit") is False
    assert field(result, "license_scan") == expected_license("comp-foo")
    assert field(result, "secret_scan") == expected_secret()


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    write_stand_ins(repo_root, log_path, hit=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c["call"] for c in calls]
    assert "provenance_checker.check_provenance" in names
    assert "license_scanner.scan" not in names, names
    assert "secret_scanner.scan" not in names, names

    assert field(result, "provenance_hit") is True