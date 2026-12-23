# hotdocs-criterion: sha256:dbb6361c612ff29a172f1fc6d7738381293a54fc10a59f614ce4ff9f7586d376
import json
import os
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE_HASH = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}
ASSETS = [{"kind": "python", "path": ".", "definition_sha256": None,
           "adapter_sha256": "sha256:" + "d" * 64,
           "versions": {"python": "3.12.4"}, "lockfile_sha256": None}]

MISS = {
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

SEALED_MISS = {
    "hit": False, "sealed": False, "reason": "not_sealed",
    "verification_report": None, "license_scan": None, "secret_scan": None,
    "owners": None, "source_hash": None, "written_at": None,
}


def license_result(evaluated=True, reason=None):
    return {
        "component_id": "comp-foo",
        "gate_version": ("license_scanner@4.0.3+9f2c41ab07de" if evaluated
                         else "license_scanner@4.0.0-" + str(reason)),
        "evaluated": evaluated,
        "reason": reason,
        "similarity_score": 0.1 if evaluated else None,
        "block_threshold": 0.7 if evaluated else None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


SECRET = {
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


def report(**overrides):
    r = {
        "component_id": "comp-foo",
        "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001",
                      "kind": "generated-test", "result": "pass"}],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": ASSETS,
        "drivers": [],
        "overall": "pass",
    }
    r.update(overrides)
    return r


def gen_result(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": BUNDLE_HASH,
        "model": "m",
        "prompt_version": "v11",
        "cache_hit": False,
        "files": {} if files is None else files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def attempt(outcome, error_category=None, surface_ok=True, overall="pass",
            failed=None):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed or [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def loop_result(passed, stop_reason, att, generation_result,
                verification_report, surface_report):
    return {
        "passed": passed,
        "stop_reason": stop_reason,
        "attempts": [att],
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": surface_report,
    }


PASSING = loop_result(
    True, "passed", attempt("passed"),
    gen_result(files={"foo.py": "x = 1\n"}), report(),
    {"ok": True, "findings": []},
)


def failing_verification(rep):
    return loop_result(
        False, "max_attempts",
        attempt("verification_failed", overall="fail", failed=["R-FOO-001"]),
        gen_result(files={"foo.py": "x = 1\n"}), rep,
        {"ok": True, "findings": []},
    )


def header(log):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(fn, **data):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'data': data}, default=repr) + '\\n')\n"
    )


def write_fake(repo, slug, module, source):
    d = repo / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def make_repo(tmp_path, run_result=PASSING, lic=None):
    if lic is None:
        lic = license_result()
    repo = tmp_path / "repo"
    log = tmp_path / "calls.log"
    comp = repo / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n"
    )
    h = header(log)

    write_fake(repo, "provenance-checker", "provenance_checker", h + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return types.SimpleNamespace(spec_bundle_hash=" + repr(BUNDLE_HASH)
        + ", spec_bundle_parts=" + repr(PARTS)
        + ", gate_versions=" + repr(GATE_VERSIONS)
        + ", assets=" + repr(ASSETS) + ", drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return " + repr(MISS) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return " + repr(SEALED_MISS) + "\n"
    ))

    bundle = {
        "component_id": "comp-foo", "spec_bundle_hash": BUNDLE_HASH,
        "spec": "spec", "interface": "iface", "constraints": "",
        "dependency_interfaces": {}, "dependency_context": {},
        "dependency_usage": {}, "vars": {}, "glossary": "",
        "hint_code": None, "spec_bundle_parts": PARTS,
    }
    crit_bundle = {
        "component_id": "comp-foo", "criterion_id": "AC-FOO-001",
        "covers": "R-FOO-001", "criterion_text": "", "requirement_text": "",
        "interface": "", "glossary": "", "dependency_interfaces": {},
        "testing": "", "fixtures": {},
    }
    write_fake(repo, "spec-bundle-assembler", "spec_bundle_assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return " + repr(bundle) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return " + repr(crit_bundle) + "\n"
    ))

    write_fake(repo, "generation-loop", "generation_loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, seed=seed,\n"
        "         retry_feedback=retry_feedback, mode=mode, max_attempts=max_attempts)\n"
        "    return " + repr(run_result) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed)\n"
        "    def test_author(b):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(b):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_fake(repo, "provenance-tracker", "provenance_tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    ))

    write_fake(repo, "verifier-orchestrator", "verifier_orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(report()) + "\n"
    ))

    write_fake(repo, "license-scanner", "license_scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(lic) + "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version')\n"
        "    return " + repr(lic["gate_version"]) + "\n"
    ))

    write_fake(repo, "secret-scanner", "secret_scanner", h + (
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version')\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_fake(repo, "provenance-writer", "provenance_writer", h + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n"
    ))

    write_fake(repo, "spec-reviewer", "spec_reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('glossary_judge')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    _log('spec_reviewer_main')\n"
        "    return 0\n"
    ))
    return repo, log


def calls(log):
    if not Path(log).exists():
        return []
    return [json.loads(line) for line in Path(log).read_text().splitlines() if line.strip()]


def run_text(repo, monkeypatch, capsys, extra=None):
    monkeypatch.chdir(repo)
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo)]
    if extra:
        argv += extra
    rc = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return rc, out


def test_json_output_and_arguments(tmp_path, monkeypatch, capsys):
    repo, log = make_repo(tmp_path)
    monkeypatch.chdir(repo)
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--seed=2",
        "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(repo),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    data = json.loads(out.strip())
    assert field(data, "blocked") is False
    ra = [c for c in calls(log) if c["fn"] == "run_attempts"]
    assert len(ra) == 1
    assert ra[0]["data"]["model"] == "m"
    assert ra[0]["data"]["seed"] == 2
    assert ra[0]["data"]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_output_space_separated_flags(tmp_path, monkeypatch, capsys):
    repo, log = make_repo(tmp_path)
    monkeypatch.chdir(repo)
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model", "m", "--repo-root", str(repo),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, monkeypatch, capsys):
    err = {"category": "empty_response", "message": "no files"}
    result = loop_result(
        False, "max_attempts",
        attempt("generation_failed", error_category="empty_response",
                surface_ok=None, overall=None),
        gen_result(files={}, model_call_error=err), None, None,
    )
    repo, log = make_repo(tmp_path, run_result=result)
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, monkeypatch, capsys):
    surface = {"ok": False, "findings": [
        {"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    result = loop_result(
        False, "max_attempts",
        attempt("surface_failed", surface_ok=False, overall=None),
        gen_result(files={"foo.py": "x = 1\n"}), None, surface,
    )
    repo, log = make_repo(tmp_path, run_result=result)
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001",
                   "kind": "generated-test", "result": "fail",
                   "failure_origin": "test",
                   "failure_detail": {"message": "test authoring failed: network: dropped"}}],
        requirement_results={"R-FOO-001": "fail"},
    )
    repo, log = make_repo(tmp_path, run_result=failing_verification(rep))
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_set_actual_is_sorted_list(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001",
                   "kind": "generated-test", "result": "fail",
                   "failure_origin": "implementation",
                   "failure_detail": {"message": "mismatch", "expected": 1,
                                      "actual": {"b", "a"}}}],
        requirement_results={"R-FOO-001": "fail"},
    )
    repo, log = make_repo(tmp_path, run_result=failing_verification(rep))
    rc, out = run_text(repo, monkeypatch, capsys, ["--format=json"])
    assert rc == 1
    data = json.loads(out.strip())
    verification = field(data, "verification")
    crit = field(verification, "criteria")[0]
    assert field(field(crit, "failure_detail"), "actual") == ["a", "b"]


def test_mutation_error_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        mutation_score=None,
        mutation_threshold=None,
        mutation_mutants=None,
        mutation_killed=None,
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    repo, log = make_repo(tmp_path, run_result=failing_verification(rep))
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_score_below_threshold_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        mutation_score=0.6052631578947368,
        mutation_killed=23,
        mutation_mutants=38,
        mutation_threshold=0.8,
        mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    repo, log = make_repo(tmp_path, run_result=failing_verification(rep))
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_failed_criterion_message_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-002", "covers": "R-FOO-002",
                   "kind": "generated-test", "result": "fail",
                   "failure_origin": "implementation",
                   "failure_detail": {"message": "expected 3, got 4"}}],
        requirement_results={"R-FOO-002": "fail"},
    )
    repo, log = make_repo(tmp_path, run_result=failing_verification(rep))
    rc, out = run_text(repo, monkeypatch, capsys)
    assert rc == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_not_evaluated_text(tmp_path, monkeypatch, capsys):
    repo, log = make_repo(
        tmp_path, lic=license_result(evaluated=False, reason="no-reference-corpus"))
    rc, out = run_text(repo, monkeypatch, capsys)
    assert "license_scan not evaluated: no-reference-corpus" in out


USAGE_CASES = [
    "no_model",
    "unknown_component",
    "bad_seed",
    "bad_format",
    "unknown_argument",
    "wrong_first_word",
    "model_last_without_value",
]


def usage_argv(case, repo):
    root = "--repo-root=" + str(repo)
    if case == "no_model":
        return ["generate", "comp-foo", root]
    if case == "unknown_component":
        return ["generate", "comp-nope", "--model=m", root]
    if case == "bad_seed":
        return ["generate", "comp-foo", "--model=m", "--seed=x", root]
    if case == "bad_format":
        return ["generate", "comp-foo", "--model=m", "--format=bogus", root]
    if case == "unknown_argument":
        return ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown", root]
    if case == "wrong_first_word":
        return ["build", "comp-foo", "--model=m"]
    if case == "model_last_without_value":
        return ["generate", "comp-foo", root, "--model"]
    raise AssertionError(case)


@pytest.mark.parametrize("case", USAGE_CASES)
def test_usage_errors(tmp_path, monkeypatch, capsys, case):
    repo, log = make_repo(tmp_path)
    monkeypatch.chdir(repo)
    rc = component_gate_runner.main(usage_argv(case, repo))
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, "nothing printed to stderr"
    assert lines[0].startswith("usage error: ")
    assert calls(log) == []