# hotdocs-criterion: sha256:64df04238b3847efe6a8201afe7602b8b52d3b589f456e21133d0a9f905d2888
import json
from pathlib import Path

import pytest

import component_gate_runner


H_BUNDLE = "sha256:" + "0" * 64
H_SPEC = "sha256:" + "1" * 64
H_DEP = "sha256:" + "2" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------- builders

def gen_result(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": H_BUNDLE,
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"} if files is None else files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def attempt(number, outcome, error_category=None, surface_ok=True,
            overall="pass", failed_requirements=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed_requirements or [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def report(overall="pass", criteria=None, **overrides):
    value = {
        "component_id": "comp-foo",
        "criteria": criteria if criteria is not None else [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }
    value.update(overrides)
    return value


def loop_result(passed, attempts, generation_result, verification_report,
                surface_report=None, stop_reason=None):
    return {
        "passed": passed,
        "stop_reason": stop_reason or ("passed" if passed else "max_attempts"),
        "attempts": attempts,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": surface_report,
    }


def passing_loop():
    return loop_result(
        True,
        [attempt(1, "passed")],
        gen_result(),
        report("pass"),
        {"ok": True, "findings": []},
    )


def license_result(evaluated=True, reason=None):
    return {
        "component_id": "comp-foo",
        "gate_version": ("license_scanner@4.0.3+" + "a" * 12) if evaluated
        else "license_scanner@4.0.0-" + str(reason),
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


# ---------------------------------------------------------------- fakes

def log_header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    entry = dict(kw)\n"
        "    entry['fn'] = fn\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry, default=str) + '\\n')\n"
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def setup_repo(tmp_path, loop, license=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    header = log_header(log_path)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    miss = {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }
    write_fake(repo_root, "provenance-checker", header +
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash=" + repr(H_BUNDLE) + ",\n"
        "        spec_bundle_parts=" + repr({"spec": H_SPEC, "dependency_code": H_DEP}) + ",\n"
        "        gate_versions=" + repr(gate_versions) + ",\n"
        "        assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return " + repr(miss) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    bundle = {
        "component_id": "comp-foo",
        "spec_bundle_hash": H_BUNDLE,
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": H_SPEC, "dependency_code": H_DEP},
    }
    write_fake(repo_root, "spec-bundle-assembler", header +
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return " + repr(bundle) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {}\n"
    )

    write_fake(repo_root, "generation-loop", header +
        "RESULT = " + repr(loop) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, seed=seed,\n"
        "         retry_feedback=retry_feedback, mode=mode, max_attempts=max_attempts)\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    return (lambda b: None, lambda b: None)\n"
    )

    write_fake(repo_root, "provenance-tracker", header +
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    )

    write_fake(repo_root, "verifier-orchestrator", header +
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(report("pass")) + "\n"
    )

    lic = license if license is not None else license_result()
    write_fake(repo_root, "license-scanner", header +
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(lic) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(lic["gate_version"]) + "\n"
    )

    write_fake(repo_root, "secret-scanner", header +
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )

    write_fake(repo_root, "provenance-writer", header +
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n"
    )

    write_fake(repo_root, "spec-reviewer", header +
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
    )

    return repo_root, log_path


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def run_text(capsys, repo_root, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    argv += extra or []
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


# ---------------------------------------------------------------- tests

def test_json_pass_passes_model_seed_and_retry_feedback(tmp_path, capsys):
    repo_root, log_path = setup_repo(tmp_path, passing_loop())
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--seed=2",
        "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert field(doc, "blocked") is False
    runs = [c for c in read_calls(log_path) if c["fn"] == "run_attempts"]
    assert len(runs) == 1
    assert runs[0]["model"] == "m"
    assert runs[0]["seed"] == 2
    assert runs[0]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_pass_with_separate_flag_values(tmp_path, capsys):
    repo_root, log_path = setup_repo(tmp_path, passing_loop())
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model", "m", "--repo-root", str(repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, capsys):
    err = {"category": "empty_response", "message": "no files"}
    loop = loop_result(
        False,
        [attempt(1, "generation_failed", error_category="empty_response",
                 surface_ok=None, overall=None)],
        gen_result(files={}, model_call_error=err),
        None,
        None,
        stop_reason="max_attempts",
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, capsys):
    surface = {"ok": False, "findings": [
        {"kind": "asset_name_missing", "message": "static/a.js: no interface file"},
    ]}
    loop = loop_result(
        False,
        [attempt(1, "surface_failed", surface_ok=False, overall=None)],
        gen_result(files={"foo.py": "x = 1\n"}),
        None,
        surface,
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, capsys):
    rep = report("fail", criteria=[
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
         "result": "fail", "failure_origin": "test",
         "failure_detail": {"message": "test authoring failed: network: dropped"}},
    ])
    loop = loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail",
                 failed_requirements=["R-FOO-001"])],
        gen_result(),
        rep,
        {"ok": True, "findings": []},
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual_to_sorted_list(tmp_path, capsys):
    rep = report("fail", criteria=[
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
         "result": "fail", "failure_origin": "implementation",
         "failure_detail": {"message": "mismatch", "expected": 1, "actual": {"b", "a"}}},
    ])
    loop = loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail",
                 failed_requirements=["R-FOO-001"])],
        gen_result(),
        rep,
        {"ok": True, "findings": []},
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root, ["--format=json"])
    assert code == 1
    doc = json.loads(out)
    verification = field(doc, "verification")
    criteria = field(verification, "criteria")
    assert criteria[0]["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, capsys):
    rep = report(
        "fail",
        mutation_score=None,
        mutation_threshold=None,
        mutation_mutants=None,
        mutation_killed=None,
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    loop = loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail")],
        gen_result(),
        rep,
        {"ok": True, "findings": []},
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_below_threshold_text(tmp_path, capsys):
    rep = report(
        "fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                   "result": "pass"}],
        mutation_score=0.6052631578947368,
        mutation_killed=23,
        mutation_mutants=38,
        mutation_threshold=0.8,
        mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    loop = loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail")],
        gen_result(),
        rep,
        {"ok": True, "findings": []},
        stop_reason="mutation",
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, capsys):
    rep = report("fail", criteria=[
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled",
         "result": "fail", "failure_origin": "implementation",
         "failure_detail": {"message": "expected 3, got 4"}},
    ])
    loop = loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail",
                 failed_requirements=["R-FOO-002"])],
        gen_result(),
        rep,
        {"ok": True, "findings": []},
    )
    repo_root, _ = setup_repo(tmp_path, loop)
    code, out = run_text(capsys, repo_root)
    assert code == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_not_evaluated_text(tmp_path, capsys):
    repo_root, _ = setup_repo(
        tmp_path, passing_loop(),
        license=license_result(evaluated=False, reason="no-reference-corpus"),
    )
    code, out = run_text(capsys, repo_root)
    assert "license_scan not evaluated: no-reference-corpus" in out


USAGE_CASES = [
    ("no_model", lambda r: ["generate", "comp-foo", "--repo-root=" + r]),
    ("unknown_component", lambda r: ["generate", "comp-nope", "--model=m", "--repo-root=" + r]),
    ("bad_seed", lambda r: ["generate", "comp-foo", "--model=m", "--seed=x", "--repo-root=" + r]),
    ("bad_format", lambda r: ["generate", "comp-foo", "--model=m", "--format=bogus", "--repo-root=" + r]),
    ("unknown_argument", lambda r: ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown",
                                    "--repo-root=" + r]),
    ("wrong_first_word", lambda r: ["build", "comp-foo", "--model=m", "--repo-root=" + r]),
    ("model_last_no_value", lambda r: ["generate", "comp-foo", "--repo-root=" + r, "--model"]),
]


@pytest.mark.parametrize("name,make_argv", USAGE_CASES, ids=[c[0] for c in USAGE_CASES])
def test_usage_errors(tmp_path, capsys, name, make_argv):
    repo_root, log_path = setup_repo(tmp_path, passing_loop())
    capsys.readouterr()
    code = component_gate_runner.main(make_argv(str(repo_root)))
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "nothing printed to stderr"
    assert lines[0].startswith("usage error: ")
    assert read_calls(log_path) == []