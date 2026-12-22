# hotdocs-criterion: sha256:783ec8fb3a71dd2f4f02b140af3fc5aef2f3e22f711ca866e0082291c3a4ef23
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_KEY = {
    "owners": ["pipeline-team"],
    "source_path": "pipeline/foo/",
    "source_hash": "sha256:k",
    "verifier_version": "verifier-orchestrator@2.0.0",
}


def make_report(overall):
    second = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"}
    req2 = "pass"
    if overall == "fail":
        second = {
            "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail",
            "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
            "failure_origin": "implementation",
        }
        req2 = "fail"
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            second,
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": req2},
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

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:aa",
    "model": "m",
    "prompt_version": "v1",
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

HEADER = '''import json

def _log(name, **kw):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"name": name, "args": kw}, default=repr) + "\\n")

def _f(v, n):
    if isinstance(v, dict):
        return v.get(n)
    return getattr(v, n, None)

class _Obj:
    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

'''


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def build(repo_root, log_path, sealed_key, verify_overall):
    head = "LOG = " + repr(str(log_path)) + "\n" + HEADER
    report = make_report(verify_overall)

    write_module(repo_root, "provenance-checker", head
        + "SEALED = " + repr(sealed_key) + "\n"
        + "GATES = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        + "PARTS = " + repr({"spec": "sha256:bb", "dependency_code": "sha256:cc"}) + "\n"
        + '''
def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=str(repo_root))
    if SEALED is None:
        return None
    return _Obj(owners=list(SEALED["owners"]), source_path=SEALED["source_path"],
                source_hash=SEALED["source_hash"], verifier_version=SEALED["verifier_version"])

def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=str(repo_root))
    return _Obj(spec_bundle_hash="sha256:aa", spec_bundle_parts=dict(PARTS),
                gate_versions=dict(GATES), assets=[], drivers=[])

def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, repo_root=str(repo_root))
    return {"hit": False, "reason": "no manifest", "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": []}

def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=str(repo_root))
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
''')

    write_module(repo_root, "spec-bundle-assembler", head + '''
class PreconditionFailure(Exception):
    pass

def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=str(repo_root), mode=mode)
    return {"component_id": component_id, "spec_bundle_hash": "sha256:aa", "spec": "",
            "interface": "", "constraints": "", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None, "spec_bundle_parts": {"spec": "sha256:bb", "dependency_code": "sha256:cc"}}

def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id)
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": ""}
''')

    write_module(repo_root, "generation-loop", head
        + "GEN_RESULT = " + repr(GEN_RESULT) + "\n"
        + "REPORT = " + repr(make_report("pass")) + "\n"
        + '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=str(repo_root))
    def test_author(bundle):
        return {"model_call_error": None, "file": None}
    def judge(bundle):
        return {"result": "pass", "rationale": None}
    return (test_author, judge)

def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=str(repo_root), model=model)
    attempt = {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
               "surface_ok": True, "overall": "pass", "failed_requirements": [],
               "transcript_sha256": None, "reauthored_tests": []}
    on_attempt(attempt, GEN_RESULT, REPORT)
    return {"passed": True, "stop_reason": "passed", "attempts": [attempt],
            "generation_result": GEN_RESULT, "verification_report": REPORT,
            "surface_report": {"ok": True, "findings": []}}
''')

    write_module(repo_root, "provenance-tracker", head + '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, repo_root=str(repo_root))
    return {"attempt_id": "2026-10-25T14:32:01Z-a1b2c3", "component_id": component_id,
            "timestamp": "2026-10-25T14:32:01Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}

def last_requirement_failures(component_id, repo_root):
    return []

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}
''')

    write_module(repo_root, "verifier-orchestrator", head
        + "REPORT = " + repr(report) + "\n"
        + '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id, repo_root=str(repo_root))
    return REPORT
''')

    write_module(repo_root, "license-scanner", head
        + "RESULT = " + repr(LICENSE_RESULT) + "\n"
        + '''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=str(repo_root))
    return RESULT

def gate_version(repo_root):
    return RESULT["gate_version"]
''')

    write_module(repo_root, "secret-scanner", head
        + "RESULT = " + repr(SECRET_RESULT) + "\n"
        + '''
def scan(repo_root):
    _log("secret_scan", repo_root=str(repo_root))
    return RESULT

def scan_files(paths, repo_root=None):
    return RESULT

def gate_version(repo_root):
    return RESULT["gate_version"]

def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
''')

    write_module(repo_root, "provenance-writer", head + '''
class InvalidSealedInputError(Exception):
    pass

class MissingInputError(Exception):
    pass

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, repo_root=str(repo_root))
    return None

def write_sealed_provenance(component_id, inputs, repo_root):
    names = ("component_id", "owners", "source_path", "source_hash",
             "verifier_version", "verification_report")
    _log("write_sealed_provenance", component_id=component_id,
         inputs={n: _f(inputs, n) for n in names}, repo_root=str(repo_root))
    return None
''')

    write_module(repo_root, "spec-reviewer", head + '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=str(repo_root))
    return []

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}

def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge

def main(argv=None):
    return 0
''')
    return report


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def names_of(entries):
    return [e["name"] for e in entries]


def setup(tmp_path, sealed_key, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    report = build(repo_root, log_path, sealed_key, overall)
    return repo_root, log_path, report


def test_sealed_component_passing_verification(tmp_path):
    repo_root, log_path, report = setup(tmp_path, SEALED_KEY, "pass")
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    names = names_of(entries)
    for never in ("check_provenance", "current_provenance_key", "assemble",
                  "run_attempts", "write_attempt_record", "write_provenance"):
        assert names.count(never) == 0, (never, names)
    for once in ("verify", "license_scan", "secret_scan"):
        assert names.count(once) == 1, (once, names)
    assert names.count("write_sealed_provenance") == 1, names

    idx = names.index("write_sealed_provenance")
    assert idx > names.index("verify")
    assert idx > names.index("license_scan")
    assert idx > names.index("secret_scan")

    args = entries[idx]["args"]
    assert args["component_id"] == "comp-foo"
    inputs = args["inputs"]
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verification(tmp_path):
    repo_root, log_path, report = setup(tmp_path, SEALED_KEY, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    entries = read_log(log_path)
    names = names_of(entries)
    assert names.count("write_sealed_provenance") == 1, names
    inputs = entries[names.index("write_sealed_provenance")]["args"]["inputs"]
    assert inputs["verification_report"] == report
    assert inputs["verification_report"]["overall"] == "fail"


def test_non_sealed_component_takes_generation_path(tmp_path):
    repo_root, log_path, _report = setup(tmp_path, None, "pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = names_of(read_log(log_path))
    assert names.count("write_sealed_provenance") == 0, names
    assert names.count("make_closures") == 0, names

    expected = ["current_provenance_key", "check_provenance", "assemble", "run_attempts",
                "write_attempt_record", "license_scan", "secret_scan", "write_provenance"]
    for name in expected:
        assert names.count(name) == 1, (name, names)
    positions = [names.index(n) for n in expected]
    assert positions == sorted(positions), names

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False