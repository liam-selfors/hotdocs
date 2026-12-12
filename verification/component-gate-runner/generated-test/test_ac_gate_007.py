# hotdocs-criterion: sha256:ec8abed6e3357a68b47c4e3ee04e534dc5d9aeab0535bfb268ce999524df1639
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HEADER = r'''
import json


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getitem__(self, k):
        return self.__dict__[k]

    def get(self, k, d=None):
        return self.__dict__.get(k, d)


def _log(name, **kw):
    rec = {"name": name}
    rec.update(kw)
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def _cfg():
    with open(CFG) as f:
        return json.load(f)
'''

PROVENANCE_CHECKER = r'''
def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=str(repo_root))
    if not _cfg()["sealed"]:
        return None
    return _Obj(
        owners=["pipeline-team"],
        source_path="pipeline/foo/",
        source_hash="sha256:k",
        verifier_version="verifier-orchestrator@2.0.0",
    )


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=str(repo_root))
    return _Obj(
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
        assets=[],
        drivers=[],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, repo_root=str(repo_root))
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=str(repo_root))
    return {
        "hit": False, "sealed": False, "reason": "not_sealed",
        "verification_report": None, "license_scan": None, "secret_scan": None,
        "owners": None, "source_hash": None, "written_at": None,
    }
'''

SPEC_BUNDLE_ASSEMBLER = r'''
def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=str(repo_root), mode=mode)
    return {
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


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "",
    }
'''

GENERATION_LOOP = r'''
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
    gen = {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc",
        "model": model,
        "prompt_version": "v11",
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
    rep = _cfg()["report"]
    attempt = {
        "number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
        "surface_ok": True, "overall": "pass", "failed_requirements": [],
        "transcript_sha256": None, "reauthored_tests": [],
    }
    if on_attempt is not None:
        on_attempt(attempt, gen, rep)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [attempt],
        "generation_result": gen,
        "verification_report": rep,
        "surface_report": {"ok": True, "findings": []},
    }
'''

PROVENANCE_TRACKER = r'''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, repo_root=str(repo_root),
         spec_bundle_hash=spec_bundle_hash)
    return {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures")
    return []
'''

VERIFIER_ORCHESTRATOR = r'''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id, repo_root=str(repo_root),
         judge_callable=callable(judge), test_author_callable=callable(test_author))
    return _cfg()["report"]
'''

LICENSE_SCANNER = r'''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=str(repo_root))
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


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = r'''
def _result(scope):
    return {
        "scope": scope,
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


def scan(repo_root):
    _log("secret_scan", repo_root=str(repo_root))
    return _result("full")


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _result("precommit")


def gate_version(repo_root):
    return "secret_scanner@0.0.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = r'''
class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def _get(v, k):
    return v[k] if isinstance(v, dict) else getattr(v, k)


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, repo_root=str(repo_root))


def write_sealed_provenance(component_id, inputs, repo_root):
    _log(
        "write_sealed_provenance",
        component_id=component_id,
        repo_root=str(repo_root),
        inputs_is_dict=isinstance(inputs, dict),
        inputs={k: _get(inputs, k) for k in ("component_id", "owners", "source_path",
                                             "source_hash", "verifier_version",
                                             "verification_report")},
    )
'''

SPEC_REVIEWER = r'''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=str(repo_root))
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


def _report(overall):
    if overall == "pass":
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "pass"}
    else:
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "fail",
             "failure_origin": "implementation",
             "failure_detail": {"message": "result.x equals 1 failed", "expected": 1, "actual": 2}},
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "fail"}
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": req,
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


def _setup(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    cfg = tmp_path / "config.json"
    log.write_text("")
    report = _report(overall)
    cfg.write_text(json.dumps({"sealed": sealed, "report": report}))
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        src = "LOG = " + repr(str(log)) + "\n" + "CFG = " + repr(str(cfg)) + "\n" + HEADER + body
        (d / (module + ".py")).write_text(src)
    return repo_root, log, report


def _calls(log):
    return [json.loads(line) for line in Path(log).read_text().splitlines() if line.strip()]


def _names(calls):
    return [c["name"] for c in calls]


def test_sealed_component_pass_skips_generation_and_writes_sealed_provenance(tmp_path):
    repo_root, log, report = _setup(tmp_path, sealed=True, overall="pass")
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    names = _names(calls)
    for never in ("check_provenance", "current_provenance_key", "assemble", "run_attempts",
                  "write_attempt_record", "write_provenance"):
        assert never not in names, (never, names)
    assert names.count("verify") == 1, names
    assert names.count("license_scan") == 1, names
    assert names.count("secret_scan") == 1, names
    assert names.count("write_sealed_provenance") == 1, names

    w = names.index("write_sealed_provenance")
    assert names.index("verify") < w
    assert names.index("license_scan") < w
    assert names.index("secret_scan") < w

    wcall = calls[w]
    assert wcall["component_id"] == "comp-foo"
    inputs = wcall["inputs"]
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_fail_blocks_and_still_writes_sealed_provenance(tmp_path):
    repo_root, log, report = _setup(tmp_path, sealed=True, overall="fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    calls = _calls(log)
    names = _names(calls)
    assert names.count("write_sealed_provenance") == 1, names
    wcall = calls[names.index("write_sealed_provenance")]
    assert wcall["inputs"]["verification_report"] == report
    assert wcall["inputs"]["verification_report"]["overall"] == "fail"


def test_non_sealed_component_never_writes_sealed_provenance(tmp_path):
    repo_root, log, report = _setup(tmp_path, sealed=False, overall="pass")

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = _names(_calls(log))
    assert "write_sealed_provenance" not in names, names
    assert "make_closures" not in names, names

    tracked = ["current_provenance_key", "check_provenance", "assemble", "run_attempts",
               "write_attempt_record", "license_scan", "secret_scan", "write_provenance"]
    for name in tracked:
        assert names.count(name) == 1, (name, names)
    assert [n for n in names if n in tracked] == tracked, names