# hotdocs-criterion: sha256:7467239bd8a30897cc5dc1324548b2dc46a171d0f861bd174103572f5c9b7fae
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = r'''
import json


def _log(fn, **kwargs):
    with open(_LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"fn": fn, "args": kwargs}, default=repr) + "\n")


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

PROVENANCE_CHECKER = r'''

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=repo_root)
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
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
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
    _log("check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": "pass"},
        "license_scan": None,
        "secret_scan": None,
        "owners": ["pipeline-team"],
        "source_hash": "sha256:k",
        "written_at": "2026-11-02T00:00:00Z",
    }
'''

SPEC_BUNDLE_ASSEMBLER = r'''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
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
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)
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
    _log("criterion_headers", component_id=component_id, repo_root=repo_root)
    return {}
'''

GENERATION_LOOP = r'''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=repo_root, model=model,
         mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)
    return _RESULT


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

VERIFIER_ORCHESTRATOR = r'''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id=component_id, repo_root=repo_root, mutate=mutate)
    return _V(component_id)


def main(argv=None):
    _log("verifier_main")
    return 0
'''

LICENSE_SCANNER = r'''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=repo_root)
    return _L(component_id)


def gate_version(repo_root):
    _log("license_gate_version", repo_root=repo_root)
    return "ls@1"


def main(argv=None):
    _log("license_main")
    return 0
'''

SECRET_SCANNER = r'''

def scan(repo_root):
    _log("secret_scan", repo_root=repo_root)
    return _S()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths=paths, repo_root=repo_root)
    result = _S()
    result["scope"] = "precommit"
    return result


def gate_version(repo_root):
    _log("secret_gate_version", repo_root=repo_root)
    return "ss@1"


def propose(repo_root):
    _log("secret_propose", repo_root=repo_root)
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}


def main(argv=None):
    _log("secret_main")
    return 0
'''

PROVENANCE_WRITER = r'''

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id=component_id, repo_root=repo_root)
    return {}


def main(argv=None):
    _log("writer_main")
    return 0
'''

PROVENANCE_TRACKER = r'''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         repo_root=repo_root)
    return {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", repo_root=repo_root)
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
        "notes": [],
    }


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id=component_id, repo_root=repo_root)
    return []


def main(argv=None):
    _log("tracker_main")
    return 0
'''

SPEC_REVIEWER = r'''

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("review_check", targets=targets, repo_root=repo_root)
    return {
        "targets": list(targets),
        "criteria_checked": [],
        "findings": [],
        "gaps": [],
        "writable": {},
        "lint_findings": [],
        "proposals": [],
        "cached": [],
        "degraded": False,
    }


def glossary_judge(model, llm_backend=None):
    _log("glossary_judge", model=model)

    def judge(term, local_text, glossary_text):
        return None

    return judge


def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def main(argv=None):
    _log("reviewer_main")
    return 0
'''

STANDINS = [
    ("provenance-checker", "provenance_checker", PROVENANCE_CHECKER),
    ("spec-bundle-assembler", "spec_bundle_assembler", SPEC_BUNDLE_ASSEMBLER),
    ("generation-loop", "generation_loop", GENERATION_LOOP),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER_ORCHESTRATOR),
    ("license-scanner", "license_scanner", LICENSE_SCANNER),
    ("secret-scanner", "secret_scanner", SECRET_SCANNER),
    ("provenance-writer", "provenance_writer", PROVENANCE_WRITER),
    ("provenance-tracker", "provenance_tracker", PROVENANCE_TRACKER),
    ("spec-reviewer", "spec_reviewer", SPEC_REVIEWER),
]

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Foo does foo things.\n"
)


def make_v(**over):
    report = {
        "component_id": "comp-foo",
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
    report.update(over)
    return report


def make_attempt(outcome="passed", **over):
    entry = {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "pass",
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
    entry.update(over)
    return entry


def make_generation(**over):
    result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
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
    result.update(over)
    return result


def make_loop(**over):
    result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [make_attempt()],
        "generation_result": make_generation(),
        "verification_report": make_v(),
        "surface_report": {"ok": True, "findings": []},
    }
    result.update(over)
    return result


def failed_verification_loop(report, attempt_over=None):
    attempt = make_attempt(
        "verification_failed", overall="fail", **(attempt_over or {})
    )
    return make_loop(
        passed=False,
        stop_reason="max_attempts",
        attempts=[attempt],
        verification_report=report,
    )


def make_repo(tmp_path, name, loop_result):
    root = tmp_path / name
    root.mkdir(parents=True)
    log = tmp_path / (name + ".log")
    comp = root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    for slug, module, body in STANDINS:
        directory = root / "gen" / slug
        directory.mkdir(parents=True)
        source = "_LOG = " + repr(str(log)) + "\n"
        if module == "generation_loop":
            source = source + "_RESULT = " + repr(loop_result) + "\n"
        source = source + COMMON + body
        (directory / (module + ".py")).write_text(source, encoding="utf-8")
    return root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def call_main(argv, capsys):
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def run_text(tmp_path, name, loop_result, capsys):
    root, log = make_repo(tmp_path, name, loop_result)
    return call_main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(root)], capsys
    )


def test_json_output_and_arguments_passed(tmp_path, capsys):
    root, log = make_repo(tmp_path, "json", make_loop())
    code, out, err = call_main(
        [
            "generate", "comp-foo", "--model=m", "--seed=2",
            "--retry-feedback=R-FOO-001,R-FOO-002",
            "--repo-root=" + str(root), "--format=json",
        ],
        capsys,
    )
    assert code == 0, err
    document = json.loads(out.strip())
    assert document["blocked"] is False
    calls = [c for c in read_log(log) if c["fn"] == "run_attempts"]
    assert len(calls) == 1
    args = calls[0]["args"]
    assert args["model"] == "m"
    assert args["seed"] == 2
    assert args["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_output_with_space_separated_flags(tmp_path, capsys):
    root, log = make_repo(tmp_path, "text", make_loop())
    code, out, err = call_main(
        ["generate", "comp-foo", "--model", "m", "--repo-root", str(root), "--format", "text"],
        capsys,
    )
    assert code == 0, err
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, capsys):
    error = {"category": "empty_response", "message": "no files"}
    loop = make_loop(
        passed=False,
        stop_reason="max_attempts",
        attempts=[make_attempt("generation_failed", error_category="empty_response",
                               surface_ok=None, overall=None)],
        generation_result=make_generation(files={}, model_call_error=error),
        verification_report=None,
        surface_report=None,
    )
    code, out, err = run_text(tmp_path, "mce", loop, capsys)
    assert code == 1, err
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, capsys):
    loop = make_loop(
        passed=False,
        stop_reason="max_attempts",
        attempts=[make_attempt("surface_failed", surface_ok=False, overall=None)],
        generation_result=make_generation(),
        verification_report=None,
        surface_report={
            "ok": False,
            "findings": [{"kind": "asset_name_missing", "message": "static/a.js: no interface file"}],
        },
    )
    code, out, err = run_text(tmp_path, "surface", loop, capsys)
    assert code == 1, err
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, capsys):
    report = make_v(
        overall="fail",
        criteria=[{
            "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "test authoring failed: network: dropped",
                               "expected": 1, "actual": 2},
            "failure_origin": "test",
        }],
        requirement_results={"R-FOO-001": "fail"},
    )
    code, out, err = run_text(tmp_path, "authoring", failed_verification_loop(report), capsys)
    assert code == 1, err
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual(tmp_path, capsys):
    report = make_v(
        overall="fail",
        criteria=[{
            "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "mismatch", "expected": 1, "actual": {"b", "a"}},
            "failure_origin": "implementation",
        }],
        requirement_results={"R-FOO-001": "fail"},
    )
    root, log = make_repo(tmp_path, "setjson", failed_verification_loop(report))
    code, out, err = call_main(
        ["generate", "comp-foo", "--model=m", "--format=json", "--repo-root=" + str(root)],
        capsys,
    )
    assert code == 1, err
    document = json.loads(out.strip())
    criterion = document["verification"]["criteria"][0]
    assert criterion["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, capsys):
    report = make_v(
        overall="fail",
        mutation_score=None,
        mutation_threshold=None,
        mutation_mutants=None,
        mutation_killed=None,
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    code, out, err = run_text(tmp_path, "muterr", failed_verification_loop(report), capsys)
    assert code == 1, err
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_score_below_threshold_text(tmp_path, capsys):
    report = make_v(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                   "result": "pass"}],
        requirement_results={"R-FOO-001": "pass"},
        mutation_score=0.6052631578947368,
        mutation_killed=23,
        mutation_mutants=38,
        mutation_threshold=0.8,
        mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    code, out, err = run_text(tmp_path, "mutscore", failed_verification_loop(report), capsys)
    assert code == 1, err
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, capsys):
    report = make_v(
        overall="fail",
        criteria=[{
            "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "expected 3, got 4", "expected": 3, "actual": 4},
            "failure_origin": "implementation",
        }],
        requirement_results={"R-FOO-002": "fail"},
    )
    code, out, err = run_text(tmp_path, "impl", failed_verification_loop(report), capsys)
    assert code == 1, err
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_scan_not_evaluated_text(tmp_path, capsys):
    code, out, err = run_text(tmp_path, "license", make_loop(), capsys)
    assert "license_scan not evaluated: no-reference-corpus" in out


def test_usage_errors(tmp_path, capsys, monkeypatch):
    root, log = make_repo(tmp_path, "usage", make_loop())
    monkeypatch.chdir(root)
    rr = "--repo-root=" + str(root)
    cases = [
        ["generate", "comp-foo", rr],
        ["generate", "comp-nope", "--model=m", rr],
        ["generate", "comp-foo", "--model=m", "--seed=x", rr],
        ["generate", "comp-foo", "--model=m", "--format=bogus", rr],
        ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown", rr],
        ["build", "comp-foo", "--model=m"],
        ["generate", "comp-foo", rr, "--model"],
    ]
    for argv in cases:
        code, out, err = call_main(argv, capsys)
        assert code == 2, argv
        lines = err.splitlines()
        assert lines, argv
        assert lines[0].startswith("usage error: "), (argv, err)
        assert read_log(log) == [], argv