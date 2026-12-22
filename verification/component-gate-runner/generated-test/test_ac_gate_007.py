# hotdocs-criterion: sha256:543dfeb11362716ad8d7fc2b7ed89d4922b7b6f5b020e5daa3e58077861ce098
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = '''import json
import types
from pathlib import PurePath


def _c(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, PurePath):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _c(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_c(x) for x in v]
    td = getattr(v, "to_dict", None)
    if callable(td) and not isinstance(v, type):
        try:
            return _c(td())
        except Exception:
            pass
    if callable(v):
        return "<callable>"
    if hasattr(v, "__dict__"):
        return {k: _c(x) for k, x in vars(v).items() if not k.startswith("_") and not callable(x)}
    return repr(v)


def _log(fn, ret=None, **params):
    entry = {"fn": fn, "params": {k: _c(x) for k, x in params.items()}, "ret": _c(ret)}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\\n")


def _vreport(overall, sealed):
    second = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"}
    if overall == "fail":
        second = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "fail",
                  "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
                  "failure_origin": "implementation"}
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            second,
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None if sealed else 0.92,
        "mutation_error": None,
        "mutation_threshold": None if sealed else 0.8,
        "mutation_mutants": None if sealed else 25,
        "mutation_killed": None if sealed else 23,
        "mutation_survivors": [],
        "assets": [] if sealed else [{"kind": "python", "path": ".", "definition_sha256": None,
                                      "adapter_sha256": "sha256:aa", "versions": {"python": "3.12.4"},
                                      "lockfile_sha256": None}],
        "drivers": [],
        "overall": overall,
    }


def _gen_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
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
    }
'''

PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    if SEALED:
        ret = types.SimpleNamespace(owners=["pipeline-team"], source_path="pipeline/foo/",
                                    source_hash="sha256:k",
                                    verifier_version="verifier-orchestrator@2.0.0")
    else:
        ret = None
    _log("current_sealed_key", ret, component_id=component_id, repo_root=repo_root)
    return ret


def current_provenance_key(component_id, repo_root):
    ret = types.SimpleNamespace(
        spec_bundle_hash="sha256:abc",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        },
        assets=[{"kind": "python", "path": ".", "definition_sha256": None, "adapter_sha256": "sha256:aa",
                 "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        drivers=[],
    )
    _log("current_provenance_key", ret, component_id=component_id, repo_root=repo_root)
    return ret


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    ret = {"hit": False, "reason": "no manifest", "verification_report": None,
           "license_scan": None, "secret_scan": None, "environment_changes": []}
    _log("check_provenance", ret, component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    return ret


def check_sealed_provenance(component_id, repo_root):
    ret = {"hit": False, "sealed": bool(SEALED), "reason": "no_manifest" if SEALED else "not_sealed",
           "verification_report": None, "license_scan": None, "secret_scan": None,
           "owners": None, "source_hash": None, "written_at": None}
    _log("check_sealed_provenance", ret, component_id=component_id, repo_root=repo_root)
    return ret
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    ret = {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc",
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    }
    _log("assemble", ret, component_id=component_id, repo_root=repo_root, mode=mode)
    return ret


def assemble_criterion(component_id, criterion_id, repo_root):
    ret = {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
           "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
           "dependency_interfaces": {}, "testing": ""}
    _log("assemble_criterion", ret, component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)
    return ret
'''

GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": ""}

    _log("make_closures", None, model=model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    gen = _gen_result()
    vr = _vreport("pass", False)
    attempt = {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
               "surface_ok": True, "overall": "pass", "failed_requirements": [],
               "transcript_sha256": None, "reauthored_tests": []}
    ret = {"passed": True, "stop_reason": "passed", "attempts": [attempt],
           "generation_result": gen, "verification_report": vr,
           "surface_report": {"ok": True, "findings": []}}
    _log("run_attempts", ret, component_id=component_id, bundle=bundle, repo_root=repo_root,
         model=model, mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
         seed=seed, llm_backend=llm_backend, allow_unisolated_exec=allow_unisolated_exec,
         on_attempt=on_attempt)
    if on_attempt is not None:
        on_attempt(attempt, gen, vr)
    return ret
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    ret = {"attempt_id": "2026-10-25T14:32:01Z-a1b2c3", "component_id": component_id,
           "timestamp": "2026-10-25T14:32:01Z", "spec_bundle_hash": spec_bundle_hash,
           "generation": _c(generation_result), "verification": _c(verification_report)}
    _log("write_attempt_record", ret, component_id=component_id, generation_result=generation_result,
         verification_report=verification_report, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)
    return ret


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    ret = {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
           "secret_scan": None, "not_ready_reasons": []}
    _log("check_readiness", ret, repo_root=repo_root)
    return ret


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", [], component_id=component_id, repo_root=repo_root)
    return []
'''

VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@2.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    ret = _vreport(OVERALL, True)
    _log("verify", ret, component_id=component_id, repo_root=repo_root, judge=judge, test_author=test_author)
    return ret
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    ret = {"component_id": component_id, "gate_version": "license_scanner@4.0.0-no-reference-corpus",
           "evaluated": False, "reason": "no-reference-corpus", "similarity_score": None,
           "block_threshold": None, "blocked": False, "matches": [], "notified": False,
           "notification_delivery_error": None, "cache_hit": False}
    _log("license_scanner.scan", ret, component_id=component_id, repo_root=repo_root)
    return ret


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''

def _result(scope):
    return {"scope": scope, "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "flagged": False, "matches": [], "allowed": [], "digests": [],
            "unused_allowlist_entries": [], "notified": False,
            "notification_delivery_error": None, "cache_hit": False}


def scan(repo_root):
    ret = _result("full")
    _log("secret_scanner.scan", ret, repo_root=repo_root)
    return ret


def scan_files(paths, repo_root=None):
    ret = _result("precommit")
    _log("secret_scanner.scan_files", ret, paths=paths, repo_root=repo_root)
    return ret


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


class AllowlistInvalidError(Exception):
    pass


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", None, component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", None, component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", [], component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    ret = {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
           "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}
    _log("check", ret, targets=targets, repo_root=repo_root)
    return ret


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
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def build_fakes(repo_root, log_path, sealed, overall):
    header = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "SEALED = " + repr(sealed) + "\n"
        + "OVERALL = " + repr(overall) + "\n"
    )
    for (slug, module), body in FAKES.items():
        d = Path(repo_root) / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + PRELUDE + body, encoding="utf-8")


def read_log(log_path):
    p = Path(log_path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(entries):
    return [e["fn"] for e in entries]


def setup(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, sealed, overall)
    return repo_root, log_path


SEALED_NEVER = [
    "check_provenance",
    "current_provenance_key",
    "assemble",
    "run_attempts",
    "write_attempt_record",
    "write_provenance",
]


def test_sealed_component_pass_skips_generation_and_writes_sealed_provenance(tmp_path):
    repo_root, log_path = setup(tmp_path, True, "pass")
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    called = names(entries)

    for name in SEALED_NEVER:
        assert name not in called, name + " was called for a sealed component: " + repr(called)

    assert called.count("verify") == 1, called
    assert called.count("license_scanner.scan") == 1, called
    assert called.count("secret_scanner.scan") == 1, called
    assert called.count("write_sealed_provenance") == 1, called

    i_write = called.index("write_sealed_provenance")
    assert called.index("verify") < i_write
    assert called.index("license_scanner.scan") < i_write
    assert called.index("secret_scanner.scan") < i_write

    verify_entry = entries[called.index("verify")]
    write_entry = entries[i_write]
    params = write_entry["params"]
    assert params["component_id"] == "comp-foo"
    inputs = params["inputs"]
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == verify_entry["ret"]
    assert inputs["verification_report"]["overall"] == "pass"
    assert len(inputs["verification_report"]["criteria"]) == 2

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verify_blocks_and_still_writes_sealed_provenance(tmp_path):
    repo_root, log_path = setup(tmp_path, True, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    called = names(entries)

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    assert called.count("write_sealed_provenance") == 1, called
    assert called.count("verify") == 1, called
    verify_entry = entries[called.index("verify")]
    inputs = entries[called.index("write_sealed_provenance")]["params"]["inputs"]
    assert inputs["verification_report"] == verify_entry["ret"]
    assert inputs["verification_report"]["overall"] == "fail"


def test_unsealed_component_takes_generation_path(tmp_path):
    repo_root, log_path = setup(tmp_path, False, "pass")

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    called = names(entries)

    assert "write_sealed_provenance" not in called, called
    assert "make_closures" not in called, called

    expected = [
        "current_provenance_key",
        "check_provenance",
        "assemble",
        "run_attempts",
        "write_attempt_record",
        "license_scanner.scan",
        "secret_scanner.scan",
        "write_provenance",
    ]
    for name in expected:
        assert called.count(name) == 1, name + " not called exactly once: " + repr(called)
    ordered = [n for n in called if n in expected]
    assert ordered == expected, ordered