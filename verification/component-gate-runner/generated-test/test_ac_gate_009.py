# hotdocs-criterion: sha256:52548aacfb44c793fef610d59227d127a50bc9373e6ce4943363ed174b56cd3c
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HEADER = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': kw}, default=repr) + '\\n')\n"
    "\n"
)


def _license(evaluated=True, reason=None):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de"
        if evaluated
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


def _report(criteria, overall, score=0.92, killed=23, mutants=25,
            threshold=0.8, survivors=None, mutation_error=None):
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {
            c["covers"]: ("fail" if c["result"] == "fail" else "pass") for c in criteria
        },
        "interface_drift": False,
        "mutation_score": score,
        "mutation_error": mutation_error,
        "mutation_threshold": threshold,
        "mutation_mutants": mutants,
        "mutation_killed": killed,
        "mutation_survivors": list(survivors or []),
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _pass_criterion(cid="AC-FOO-001", covers="R-FOO-001"):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def _fail_criterion(cid, covers, origin, detail):
    return {
        "id": cid,
        "covers": covers,
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": origin,
        "failure_detail": detail,
    }


def _gen(files, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _attempt(number, outcome, error_category=None, surface_ok=None, overall=None,
             failed=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": list(failed or []),
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _loop(passed, attempt, gen, report, surface=None, stop_reason=None):
    return {
        "passed": passed,
        "stop_reason": stop_reason or ("passed" if passed else "max_attempts"),
        "attempts": [attempt],
        "generation_result": gen,
        "verification_report": report,
        "surface_report": surface,
    }


def _passing_loop():
    return _loop(
        True,
        _attempt(1, "passed", surface_ok=True, overall="pass"),
        _gen({"foo.py": "x = 1\n"}),
        _report([_pass_criterion()], "pass"),
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _setup(tmp_path, loop, license_result=None, verify_report=None):
    repo_root = tmp_path / "repo"
    log = tmp_path / "calls.jsonl"
    repo_root.mkdir(parents=True, exist_ok=True)
    scenario = {
        "loop": loop,
        "license": license_result if license_result is not None else _license(),
        "verify": verify_report if verify_report is not None else _report([_pass_criterion()], "pass"),
    }
    prefix = "LOG = " + repr(str(log)) + "\n" + "SCENARIO = " + repr(scenario) + "\n" + HEADER

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
        "A fixture component.\n",
    )

    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prefix
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + '3' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prefix
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prefix
        + "def open_contradictions(component_id, repo_root):\n"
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
        "    return lambda term, local_text, glossary_text: None\n"
        "\n"
        "def main(argv=None):\n"
        "    _log('main')\n"
        "    return 0\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        prefix
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, seed=seed,\n"
        "         retry_feedback=retry_feedback, mode=mode, max_attempts=max_attempts)\n"
        "    return SCENARIO['loop']\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prefix
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return SCENARIO['verify']\n"
        "\n"
        "def main(argv=None):\n"
        "    _log('main')\n"
        "    return 0\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        prefix
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return SCENARIO['license']\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version')\n"
        "    return SCENARIO['license']['gate_version']\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prefix
        + "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version')\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prefix
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prefix
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n",
    )

    return repo_root, log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _run(argv, capsys):
    code = component_gate_runner.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_json_passed_flags_reach_run_attempts(tmp_path, capsys):
    repo_root, log = _setup(tmp_path, _passing_loop())
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--seed=2",
         "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(repo_root),
         "--format=json"],
        capsys,
    )
    assert code == 0, err
    doc = json.loads(out)
    assert field(doc, "blocked") is False
    runs = [c for c in _calls(log) if c["call"] == "run_attempts"]
    assert len(runs) == 1
    args = runs[0]["args"]
    assert args["model"] == "m"
    assert args["seed"] == 2
    assert args["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_passed_with_separate_flag_values(tmp_path, capsys):
    repo_root, log = _setup(tmp_path, _passing_loop())
    code, out, err = _run(
        ["generate", "comp-foo", "--model", "m", "--repo-root", str(repo_root),
         "--format", "text"],
        capsys,
    )
    assert code == 0, err
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, capsys):
    loop = _loop(
        False,
        _attempt(1, "generation_failed", error_category="empty_response"),
        _gen({}, model_call_error={"category": "empty_response", "message": "no files"}),
        None,
        stop_reason="max_attempts",
    )
    repo_root, log = _setup(tmp_path, loop)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, capsys):
    surface = {"ok": False, "findings": [
        {"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    loop = _loop(
        False,
        _attempt(1, "surface_failed", surface_ok=False),
        _gen({"foo.py": "x = 1\n"}),
        None,
        surface=surface,
    )
    repo_root, log = _setup(tmp_path, loop)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, capsys):
    report = _report(
        [_fail_criterion("AC-FOO-001", "R-FOO-001", "test",
                         {"message": "test authoring failed: network: dropped"})],
        "fail",
    )
    loop = _loop(
        False,
        _attempt(1, "verification_failed", surface_ok=True, overall="fail"),
        _gen({"foo.py": "x = 1\n"}),
        report,
    )
    repo_root, log = _setup(tmp_path, loop, verify_report=report)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual(tmp_path, capsys):
    report = _report(
        [_fail_criterion("AC-FOO-001", "R-FOO-001", "implementation",
                         {"message": "sets differ", "expected": ["a"], "actual": {"b", "a"}})],
        "fail",
    )
    loop = _loop(
        False,
        _attempt(1, "verification_failed", surface_ok=True, overall="fail",
                 failed=["R-FOO-001"]),
        _gen({"foo.py": "x = 1\n"}),
        report,
    )
    repo_root, log = _setup(tmp_path, loop, verify_report=report)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root),
         "--format=json"],
        capsys,
    )
    assert code == 1, err
    doc = json.loads(out)
    verification = field(doc, "verification")
    criteria = field(verification, "criteria")
    assert criteria[0]["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, capsys):
    report = _report(
        [_pass_criterion()], "fail", score=None, killed=None, mutants=None,
        threshold=None, survivors=[],
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    loop = _loop(
        False,
        _attempt(1, "verification_failed", surface_ok=True, overall="fail"),
        _gen({"foo.py": "x = 1\n"}),
        report,
    )
    repo_root, log = _setup(tmp_path, loop, verify_report=report)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_below_threshold_text(tmp_path, capsys):
    report = _report(
        [_pass_criterion()], "fail", score=0.6052631578947368, killed=23,
        mutants=38, threshold=0.8, survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    loop = _loop(
        False,
        _attempt(1, "verification_failed", surface_ok=True, overall="fail"),
        _gen({"foo.py": "x = 1\n"}),
        report,
        stop_reason="mutation",
    )
    repo_root, log = _setup(tmp_path, loop)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_verification_failed_criterion_message_text(tmp_path, capsys):
    report = _report(
        [_pass_criterion(),
         _fail_criterion("AC-FOO-002", "R-FOO-002", "implementation",
                         {"message": "expected 3, got 4"})],
        "fail",
    )
    loop = _loop(
        False,
        _attempt(1, "verification_failed", surface_ok=True, overall="fail",
                 failed=["R-FOO-002"]),
        _gen({"foo.py": "x = 1\n"}),
        report,
    )
    repo_root, log = _setup(tmp_path, loop)
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert code == 1, err
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_not_evaluated_text(tmp_path, capsys):
    repo_root, log = _setup(
        tmp_path, _passing_loop(),
        license_result=_license(evaluated=False, reason="no-reference-corpus"),
    )
    code, out, err = _run(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)], capsys
    )
    assert "license_scan not evaluated: no-reference-corpus" in out


USAGE_CASES = [
    lambda r: ["generate", "comp-foo", "--repo-root=" + r],
    lambda r: ["generate", "comp-nope", "--model=m", "--repo-root=" + r],
    lambda r: ["generate", "comp-foo", "--model=m", "--seed=x", "--repo-root=" + r],
    lambda r: ["generate", "comp-foo", "--model=m", "--format=bogus", "--repo-root=" + r],
    lambda r: ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown",
               "--repo-root=" + r],
    lambda r: ["build", "comp-foo", "--model=m", "--repo-root=" + r],
    lambda r: ["generate", "comp-foo", "--repo-root=" + r, "--model"],
]


@pytest.mark.parametrize("make_argv", USAGE_CASES)
def test_usage_errors(tmp_path, capsys, make_argv):
    repo_root, log = _setup(tmp_path, _passing_loop())
    code, out, err = _run(make_argv(str(repo_root)), capsys)
    assert code == 2
    lines = err.splitlines()
    assert lines, "expected stderr output"
    assert lines[0].startswith("usage error: ")
    assert _calls(log) == []