# hotdocs-criterion: sha256:ff8bc520142eb3284e6497627cb1b37eec92ae237defe84a1a46952dc212b936
import copy
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Default dependency results
# ---------------------------------------------------------------------------

def _verify_report(overall="pass", criteria=None, **over):
    report = {
        "component_id": "comp-foo",
        "criteria": criteria if criteria is not None else [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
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
    report.update(over)
    return report


def _generation_result(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files if files is not None else {"foo.py": "x = 1\n"},
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _attempt(outcome, error_category=None, surface_ok=True, overall="pass", failed=None):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed if failed is not None else [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _loop_result(passed, attempt, generation_result, verification_report, surface_report, stop_reason):
    return {
        "passed": passed,
        "stop_reason": stop_reason,
        "attempts": [attempt],
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": surface_report,
    }


def _passing_loop():
    return _loop_result(
        True, _attempt("passed"), _generation_result(), _verify_report("pass"),
        {"ok": True, "findings": []}, "passed",
    )


def _failing_verification_loop(report):
    return _loop_result(
        False,
        _attempt("verification_failed", overall="fail", failed=["R-FOO-001"]),
        _generation_result(),
        report,
        {"ok": True, "findings": []},
        "max_attempts",
    )


def _license(evaluated=True, reason=None):
    if evaluated:
        return {
            "component_id": "comp-foo",
            "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
            "evaluated": True,
            "reason": None,
            "similarity_score": 0.1,
            "block_threshold": 0.7,
            "blocked": False,
            "matches": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        }
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-" + reason,
        "evaluated": False,
        "reason": reason,
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret():
    return {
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


def _cfg(loop=None, verify=None, license_result=None):
    return {
        "loop": loop if loop is not None else _passing_loop(),
        "verify": verify if verify is not None else _verify_report("pass"),
        "license": license_result if license_result is not None else _license(),
        "secret": _secret(),
    }


# ---------------------------------------------------------------------------
# Stand-in sources
# ---------------------------------------------------------------------------

COMMON = (
    "\n"
    "def _log(fn, **kw):\n"
    "    entry = dict(kw)\n"
    "    entry['fn'] = fn\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class ProvenanceKey:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
    "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "            'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model, seed=seed,\n"
    "         retry_feedback=retry_feedback, mode=mode, max_attempts=max_attempts)\n"
    "    return CFG['loop']\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures', component_id=component_id)\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return CFG['verify']\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return CFG['license']\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('license_gate_version')\n"
    "    return CFG['license']['gate_version']\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return CFG['secret']\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return CFG['secret']\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('secret_gate_version')\n"
    "    return CFG['secret']['gate_version']\n"
    "\n"
    "def propose(repo_root):\n"
    "    _log('propose')\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    _log('glossary_judge')\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    _log('spec_reviewer_main')\n"
    "    return 0\n"
)

STAND_INS = {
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


def make_repo(tmp_path, cfg):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    header = "import json\nLOG = " + repr(str(log)) + "\nCFG = " + repr(cfg) + "\n" + COMMON
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + body)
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
    return repo_root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def run_main(argv):
    return component_gate_runner.main(argv)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_json_pass_with_flags_passed_to_run_attempts(tmp_path, monkeypatch, capsys):
    repo_root, log = make_repo(tmp_path, _cfg())
    monkeypatch.chdir(repo_root)
    code = run_main([
        "generate", "comp-foo", "--model=m", "--seed=2",
        "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out.strip())
    assert field(data, "blocked") is False
    calls = [c for c in read_log(log) if c["fn"] == "run_attempts"]
    assert len(calls) == 1
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 2
    assert calls[0]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_pass_with_space_separated_flags(tmp_path, monkeypatch, capsys):
    repo_root, log = make_repo(tmp_path, _cfg())
    monkeypatch.chdir(repo_root)
    code = run_main([
        "generate", "comp-foo", "--model", "m", "--repo-root", str(repo_root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, monkeypatch, capsys):
    loop = _loop_result(
        False,
        _attempt("generation_failed", error_category="empty_response", surface_ok=None, overall=None),
        _generation_result(files={}, model_call_error={"category": "empty_response", "message": "no files"}),
        None,
        None,
        "max_attempts",
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=loop))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, monkeypatch, capsys):
    loop = _loop_result(
        False,
        _attempt("surface_failed", surface_ok=False, overall=None),
        _generation_result(files={"static/a.js": "export const a = 1;\n"}),
        None,
        {"ok": False, "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]},
        "max_attempts",
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=loop))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, monkeypatch, capsys):
    report = _verify_report(
        "fail",
        criteria=[{
            "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "fail",
            "failure_origin": "test",
            "failure_detail": {"message": "test authoring failed: network: dropped"},
        }],
        requirement_results={"R-FOO-001": "fail"},
        mutation_score=None, mutation_threshold=None, mutation_mutants=None, mutation_killed=None,
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=_failing_verification_loop(report), verify=report))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual(tmp_path, monkeypatch, capsys):
    report = _verify_report(
        "fail",
        criteria=[{
            "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "sets differ", "expected": ["a"], "actual": {"b", "a"}},
        }],
        requirement_results={"R-FOO-001": "fail"},
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=_failing_verification_loop(report), verify=report))
    monkeypatch.chdir(repo_root)
    code = run_main([
        "generate", "comp-foo", "--model=m", "--format=json", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    assert code == 1
    data = json.loads(out.strip())
    verification = field(data, "verification")
    criteria = field(verification, "criteria")
    assert criteria[0]["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, monkeypatch, capsys):
    message = "mutation baseline failed in the sandbox: pytest exited 1"
    report = _verify_report(
        "fail",
        mutation_score=None, mutation_error=message, mutation_threshold=None,
        mutation_mutants=None, mutation_killed=None,
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=_failing_verification_loop(report), verify=report))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "mutation_error: " + message in out


def test_mutation_score_below_threshold_text(tmp_path, monkeypatch, capsys):
    report = _verify_report(
        "fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}],
        mutation_score=0.6052631578947368, mutation_killed=23, mutation_mutants=38,
        mutation_threshold=0.8, mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    loop = _loop_result(
        False,
        _attempt("verification_failed", overall="fail"),
        _generation_result(),
        report,
        {"ok": True, "findings": []},
        "mutation",
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=loop, verify=report))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, monkeypatch, capsys):
    report = _verify_report(
        "fail",
        criteria=[{
            "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "expected 3, got 4"},
        }],
        requirement_results={"R-FOO-002": "fail"},
    )
    loop = _loop_result(
        False,
        _attempt("verification_failed", overall="fail", failed=["R-FOO-002"]),
        _generation_result(),
        report,
        {"ok": True, "findings": []},
        "max_attempts",
    )
    repo_root, log = make_repo(tmp_path, _cfg(loop=loop, verify=report))
    monkeypatch.chdir(repo_root)
    code = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_not_evaluated_text(tmp_path, monkeypatch, capsys):
    cfg = _cfg(license_result=_license(evaluated=False, reason="no-reference-corpus"))
    repo_root, log = make_repo(tmp_path, cfg)
    monkeypatch.chdir(repo_root)
    run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert "license_scan not evaluated: no-reference-corpus" in out


USAGE_CASES = [
    ("no_model", lambda root: ["generate", "comp-foo", "--repo-root=" + root]),
    ("unknown_component", lambda root: ["generate", "comp-nope", "--model=m", "--repo-root=" + root]),
    ("bad_seed", lambda root: ["generate", "comp-foo", "--model=m", "--seed=x", "--repo-root=" + root]),
    ("bad_format", lambda root: ["generate", "comp-foo", "--model=m", "--format=bogus", "--repo-root=" + root]),
    ("unknown_argument", lambda root: ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown",
                                       "--repo-root=" + root]),
    ("wrong_first_word", lambda root: ["build", "comp-foo", "--model=m"]),
    ("model_last_no_value", lambda root: ["generate", "comp-foo", "--repo-root=" + root, "--model"]),
]


@pytest.mark.parametrize("name,build", USAGE_CASES, ids=[c[0] for c in USAGE_CASES])
def test_usage_errors(tmp_path, monkeypatch, capsys, name, build):
    repo_root, log = make_repo(tmp_path, _cfg())
    monkeypatch.chdir(repo_root)
    code = run_main(build(str(repo_root)))
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    assert lines[0].startswith("usage error: ")
    assert read_log(log) == []