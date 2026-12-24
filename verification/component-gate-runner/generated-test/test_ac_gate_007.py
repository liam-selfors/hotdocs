# hotdocs-criterion: sha256:81664fb6f452f5caa7f21bb52529f825fbb1e1950aec2b6b6a3d83e0d745dcd6
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def _report(overall):
    second = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"}
    if overall == "fail":
        second = {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
        }
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            second,
        ],
        "requirement_results": {
            "R-FOO-001": "pass",
            "R-FOO-002": "pass" if overall == "pass" else "fail",
        },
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
        "overall": overall,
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

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:aaaa",
    "model": "m",
    "prompt_version": "v11",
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

LOOP_REPORT = {
    "component_id": "comp-foo",
    "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}],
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


COMMON = '''import json
import types


def _get(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _log(fn, payload):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"fn": fn, "payload": payload}, default=str) + "\\n")
'''

PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", {"component_id": component_id})
    if not SEALED:
        return None
    return types.SimpleNamespace(
        owners=["pipeline-team"],
        source_path="pipeline/foo/",
        source_hash="sha256:k",
        verifier_version="verifier-orchestrator@2.0.0",
    )


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", {"component_id": component_id})
    return types.SimpleNamespace(
        spec_bundle_hash="sha256:aaaa",
        spec_bundle_parts={"spec": "sha256:bbbb", "dependency_code": "sha256:cccc"},
        gate_versions=dict(GATE_VERSIONS),
        assets=[{"kind": "python", "path": ".", "definition_sha256": None,
                 "adapter_sha256": "sha256:dddd",
                 "versions": {"python": "3.12.4", "packages": "sha256:eeee"},
                 "lockfile_sha256": None}],
        drivers=[],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", {"component_id": component_id, "spec_bundle_hash": spec_bundle_hash})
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
    _log("check_sealed_provenance", {"component_id": component_id})
    return {
        "hit": False,
        "sealed": True,
        "reason": "no_manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", {"component_id": component_id, "mode": mode})
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:aaaa",
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:bbbb", "dependency_code": "sha256:cccc"},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", {"component_id": component_id, "criterion_id": criterion_id})
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "R-FOO-001",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", {"model": model, "seed": seed})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", {"component_id": component_id, "model": model, "mode": mode})
    attempt = {"number": 1, "outcome": "passed", "retry_feedback": [],
               "error_category": None, "surface_ok": True, "overall": "pass",
               "failed_requirements": [], "transcript_sha256": None,
               "reauthored_tests": []}
    gen = GENERATION_RESULT
    report = LOOP_REPORT
    if on_attempt is not None:
        on_attempt(attempt, gen, report)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [attempt],
        "generation_result": gen,
        "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", {"component_id": component_id, "spec_bundle_hash": spec_bundle_hash})
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": generation_result,
        "verification": verification_report,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", {})
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", {"component_id": component_id})
    return []


def main(argv=None):
    return 0
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", {"component_id": component_id,
                    "judge_callable": callable(judge),
                    "test_author_callable": callable(test_author)})
    return REPORT


def main(argv=None):
    return 0
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", {"component_id": component_id})
    return LICENSE_RESULT


def gate_version(repo_root):
    return LICENSE_RESULT["gate_version"]


def main(argv=None):
    return 0
'''

SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan", {})
    return SECRET_RESULT


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", {})
    return SECRET_RESULT


def gate_version(repo_root):
    return SECRET_RESULT["gate_version"]


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}


class AllowlistInvalidError(Exception):
    pass


def main(argv=None):
    return 0
'''

PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", {"component_id": component_id})
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    payload = {"component_id_arg": component_id}
    for key in ("component_id", "owners", "source_path", "source_hash",
                "verifier_version", "verification_report"):
        payload[key] = _get(inputs, key)
    _log("write_sealed_provenance", payload)
    return None


def code_files(component_id, repo_root):
    return {}


def main(argv=None):
    return 0
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", {"component_id": component_id})
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", {})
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

MODULES = {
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


def write_fakes(repo_root, log, sealed, report):
    config = (
        "LOG = " + repr(str(log)) + "\n"
        + "SEALED = " + repr(sealed) + "\n"
        + "REPORT = " + repr(report) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "GENERATION_RESULT = " + repr(GENERATION_RESULT) + "\n"
        + "LOOP_REPORT = " + repr(LOOP_REPORT) + "\n"
        + "LICENSE_RESULT = " + repr(LICENSE_RESULT) + "\n"
        + "SECRET_RESULT = " + repr(SECRET_RESULT) + "\n"
    )
    for (slug, module), body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(config + COMMON + body, encoding="utf-8")


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(calls):
    return [c["fn"] for c in calls]


def setup(tmp_path, sealed, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_fakes(repo_root, log, sealed, report)
    return repo_root, log


def test_sealed_component_skips_generation_and_writes_sealed_provenance(tmp_path):
    report = _report("pass")
    repo_root, log = setup(tmp_path, True, report)
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log)
    called = names(calls)
    for never in ("check_provenance", "current_provenance_key", "assemble",
                  "run_attempts", "write_attempt_record", "write_provenance"):
        assert never not in called, never
    assert called.count("verify") == 1
    assert called.count("license_scan") == 1
    assert called.count("secret_scan") == 1
    assert called.count("write_sealed_provenance") == 1

    w = called.index("write_sealed_provenance")
    assert w > called.index("verify")
    assert w > called.index("license_scan")
    assert w > called.index("secret_scan")

    payload = calls[w]["payload"]
    assert payload["component_id_arg"] == "comp-foo"
    assert payload["component_id"] == "comp-foo"
    assert payload["owners"] == ["pipeline-team"]
    assert payload["source_path"] == "pipeline/foo/"
    assert payload["source_hash"] == "sha256:k"
    assert payload["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert payload["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verify_is_blocked_and_still_written(tmp_path):
    report = _report("fail")
    repo_root, log = setup(tmp_path, True, report)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    calls = read_log(log)
    sealed_writes = [c for c in calls if c["fn"] == "write_sealed_provenance"]
    assert len(sealed_writes) == 1
    assert sealed_writes[0]["payload"]["verification_report"] == report
    assert sealed_writes[0]["payload"]["verification_report"]["overall"] == "fail"


def test_non_sealed_component_never_writes_sealed_provenance(tmp_path):
    repo_root, log = setup(tmp_path, False, _report("pass"))

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    called = names(read_log(log))
    assert "write_sealed_provenance" not in called
    assert "make_closures" not in called

    tracked = ["current_provenance_key", "check_provenance", "assemble", "run_attempts",
               "write_attempt_record", "license_scan", "secret_scan", "write_provenance"]
    ordered = [n for n in called if n in tracked]
    assert ordered == tracked