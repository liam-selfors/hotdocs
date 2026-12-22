# hotdocs-criterion: sha256:e054cd340dab37f96f1bd624e4fcbe911512f50cb551314813d03da4a94f2b4c
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
import json
from pathlib import Path


def _log(name, **kw):
    entry = {"call": name}
    entry.update(kw)
    with open(LOG, "a") as f:
        f.write(json.dumps(entry, default=repr) + "\\n")


def _scenario():
    try:
        return Path(SCENARIO).read_text().strip()
    except OSError:
        return "pass"
'''


PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:abc"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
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
    _log("current_sealed_key", component_id=component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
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
        "spec_bundle_hash": "sha256:abc",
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
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {
        "component_id": component_id, "criterion_id": criterion_id,
        "covers": "R-FOO-001", "criterion_text": "", "requirement_text": "",
        "interface": "", "glossary": "", "dependency_interfaces": {}, "testing": "",
    }
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def _attempt(number, outcome, error_category=None, surface_ok=None, overall=None,
             failed_requirements=None):
    return {
        "number": number, "outcome": outcome, "retry_feedback": [],
        "error_category": error_category, "surface_ok": surface_ok, "overall": overall,
        "failed_requirements": failed_requirements or [], "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _gen(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo", "spec_bundle_hash": "sha256:abc", "model": "m",
        "prompt_version": "v12", "cache_hit": False,
        "files": files if files is not None else {}, "model_call_error": model_call_error,
        "refused": None, "retry_feedback": None, "mode": "single",
        "transcript_sha256": None, "turns": 1, "tool_calls": 0, "isolation": None,
    }


def _report(overall, criteria, **extra):
    rr = {}
    for c in criteria:
        rr[c["covers"]] = "pass" if c["result"] == "pass" else "fail"
    r = {
        "component_id": "comp-foo", "criteria": criteria, "requirement_results": rr,
        "interface_drift": False, "interface_drift_findings": [],
        "mutation_score": None, "mutation_error": None, "mutation_threshold": None,
        "mutation_mutants": None, "mutation_killed": None, "mutation_survivors": [],
        "assets": [], "drivers": [], "overall": overall,
    }
    r.update(extra)
    return r


def _result(passed, stop_reason, attempts, gen, report, surface):
    return {
        "passed": passed, "stop_reason": stop_reason, "attempts": attempts,
        "generation_result": gen, "verification_report": report, "surface_report": surface,
    }


_OK_SURFACE = {"ok": True, "findings": []}
_FILES = {"foo.py": "def foo():\\n    return 1\\n"}


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts", component_id=component_id, model=model, seed=seed,
         retry_feedback=retry_feedback, mode=mode, max_attempts=max_attempts)
    s = _scenario()
    if s in ("pass", "no_corpus"):
        rep = _report("pass", [{"id": "AC-FOO-001", "covers": "R-FOO-001",
                                "kind": "generated-test", "result": "pass"}],
                      mutation_score=0.9, mutation_threshold=0.8, mutation_mutants=10,
                      mutation_killed=9)
        return _result(True, "passed", [_attempt(1, "passed", surface_ok=True, overall="pass")],
                       _gen(dict(_FILES)), rep, _OK_SURFACE)
    if s == "model_call_error":
        return _result(False, "not_retried",
                       [_attempt(1, "generation_failed", error_category="empty_response")],
                       _gen({}, {"category": "empty_response", "message": "no files"}),
                       None, None)
    if s == "surface":
        surf = {"ok": False, "findings": [{"kind": "asset_error",
                                           "message": "static/a.js: no interface file"}]}
        return _result(False, "max_attempts",
                       [_attempt(1, "surface_failed", surface_ok=False)],
                       _gen({"static/a.js": "x"}), None, surf)
    if s == "test_authoring":
        crit = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "fail", "failure_origin": "test",
                 "failure_detail": {"message": "test authoring failed: network: dropped"}}]
        rep = _report("fail", crit)
    elif s == "set_actual":
        crit = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "fail", "failure_origin": "implementation",
                 "failure_detail": {"message": "sets differ", "expected": ["a"],
                                    "actual": {"b", "a"}}}]
        rep = _report("fail", crit)
    elif s == "mutation_error":
        crit = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "pass"}]
        rep = _report("fail", crit, mutation_score=None,
                      mutation_error="mutation baseline failed in the sandbox: pytest exited 1")
    elif s == "mutation_low":
        crit = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                 "result": "pass"}]
        rep = _report("fail", crit, mutation_score=0.6052631578947368, mutation_killed=23,
                      mutation_mutants=38, mutation_threshold=0.8,
                      mutation_survivors=["foo.py:12: a < b -> a >= b"],
                      mutation_error=None)
    elif s == "impl_fail":
        crit = [{"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
                 "result": "fail", "failure_origin": "implementation",
                 "failure_detail": {"message": "expected 3, got 4"}}]
        rep = _report("fail", crit)
    else:
        raise AssertionError("unknown scenario " + s)
    failed = sorted({c["covers"] for c in rep["criteria"] if c["result"] == "fail"})
    return _result(False, "max_attempts",
                   [_attempt(1, "verification_failed", surface_ok=True, overall="fail",
                             failed_requirements=failed)],
                   _gen(dict(_FILES)), rep, _OK_SURFACE)


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
        "generation": {}, "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id=component_id)
    return []
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id)
    return {
        "component_id": component_id,
        "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                      "result": "pass"}],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False, "interface_drift_findings": [],
        "mutation_score": 0.9, "mutation_error": None, "mutation_threshold": 0.8,
        "mutation_mutants": 10, "mutation_killed": 9, "mutation_survivors": [],
        "assets": [], "drivers": [], "overall": "pass",
    }
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id)
    if _scenario() == "no_corpus":
        return {
            "component_id": component_id,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False, "reason": "no-reference-corpus",
            "similarity_score": None, "block_threshold": None, "blocked": False,
            "matches": [], "notified": False, "notification_delivery_error": None,
            "cache_hit": False,
        }
    return {
        "component_id": component_id,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True, "reason": None, "similarity_score": 0.1,
        "block_threshold": 0.7, "blocked": False, "matches": [], "notified": False,
        "notification_delivery_error": None, "cache_hit": False,
    }


def gate_version(repo_root):
    return "license_scanner@4.0.3+9f2c41ab07de"
'''


SECRET_SCANNER = '''

def _result(scope):
    return {
        "scope": scope, "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False, "matches": [], "allowed": [], "digests": [],
        "unused_allowlist_entries": [], "notified": False,
        "notification_delivery_error": None, "cache_hit": False,
    }


def scan(repo_root):
    _log("secret_scan")
    return _result("full")


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _result("precommit")


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    _log("propose")
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None
'''


SPEC_REVIEWER = '''

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False,
          fresh=False):
    _log("check")
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [],
            "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id)
    return []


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


@pytest.fixture
def env(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    scenario = tmp_path / "scenario.txt"
    scenario.write_text("pass")
    header = "LOG = " + repr(str(log)) + "\nSCENARIO = " + repr(str(scenario)) + "\n"
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + COMMON + body)
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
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
        "A fixture component.\n"
    )

    class Env:
        pass

    e = Env()
    e.repo_root = repo_root
    e.log = log
    e.scenario = scenario

    def set_scenario(name):
        scenario.write_text(name)

    def calls():
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]

    e.set_scenario = set_scenario
    e.calls = calls
    return e


def _generate(env, *extra):
    return ["generate", "comp-foo", "--model=m", "--repo-root=" + str(env.repo_root)] + list(extra)


def test_json_pass_passes_model_seed_and_retry_feedback(env, capsys):
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--seed=2",
        "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(env.repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    doc = json.loads(out.strip())
    assert field(doc, "blocked") is False
    runs = [c for c in env.calls() if c["call"] == "run_attempts"]
    assert len(runs) == 1
    assert runs[0]["model"] == "m"
    assert runs[0]["seed"] == 2
    assert runs[0]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_pass_with_separate_flag_values(env, capsys):
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model", "m", "--repo-root", str(env.repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(env, capsys):
    env.set_scenario("model_call_error")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(env, capsys):
    env.set_scenario("surface")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(env, capsys):
    env.set_scenario("test_authoring")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual_to_sorted_list(env, capsys):
    env.set_scenario("set_actual")
    rc = component_gate_runner.main(_generate(env, "--format=json"))
    out = capsys.readouterr().out
    assert rc == 1
    doc = json.loads(out.strip())
    verification = field(doc, "verification")
    criteria = field(verification, "criteria")
    assert len(criteria) == 1
    assert criteria[0]["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(env, capsys):
    env.set_scenario("mutation_error")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_below_threshold_text(env, capsys):
    env.set_scenario("mutation_low")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(env, capsys):
    env.set_scenario("impl_fail")
    rc = component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert rc == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_scan_not_evaluated_text(env, capsys):
    env.set_scenario("no_corpus")
    component_gate_runner.main(_generate(env))
    out = capsys.readouterr().out
    assert "license_scan not evaluated: no-reference-corpus" in out


def _usage_cases(root):
    r = str(root)
    return [
        ["generate", "comp-foo", "--repo-root=" + r],
        ["generate", "comp-nope", "--model=m", "--repo-root=" + r],
        ["generate", "comp-foo", "--model=m", "--seed=x", "--repo-root=" + r],
        ["generate", "comp-foo", "--model=m", "--format=bogus", "--repo-root=" + r],
        ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown", "--repo-root=" + r],
        ["build", "comp-foo", "--model=m", "--repo-root=" + r],
        ["generate", "comp-foo", "--repo-root=" + r, "--model"],
    ]


@pytest.mark.parametrize("case", range(7))
def test_usage_errors_return_2_and_call_nothing(env, capsys, case):
    argv = _usage_cases(env.repo_root)[case]
    rc = component_gate_runner.main(argv)
    captured = capsys.readouterr()
    assert rc == 2, argv
    lines = captured.err.splitlines()
    assert lines, argv
    assert lines[0].startswith("usage error: "), (argv, captured.err)
    assert env.calls() == [], argv