# hotdocs-criterion: sha256:a3793bc5cc3c47c370eeaa88f22441d961d07c5ede1030f9b01698639b15c206
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    entry = {'fn': fn}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
    "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return _Key()\n"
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
    "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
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
    "    return RESULT\n"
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
    "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return {'component_id': component_id,\n"
    "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-FOO-001': 'pass'}, 'interface_drift': False,\n"
    "            'interface_drift_findings': [], 'mutation_score': 0.92, 'mutation_error': None,\n"
    "            'mutation_threshold': 0.8, 'mutation_mutants': 25, 'mutation_killed': 23,\n"
    "            'mutation_survivors': [], 'assets': [], 'drivers': [], 'overall': 'pass'}\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return LICENSE\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return LICENSE['gate_version']\n"
)

SECRET_SCANNER = (
    "def _result():\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return _result()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    r = _result()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    _log('propose')\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class InvalidSealedInputError(Exception):\n"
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
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files', component_id=component_id)\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def license_result(evaluated=True, reason=None):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de" if evaluated else "license_scanner@4.0.0-" + str(reason),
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


def attempt(number, outcome, error_category=None, surface_ok=True, overall=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def generation_result(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "m",
        "prompt_version": "v12",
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


def report(overall, criteria, **over):
    base = {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {},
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
    base.update(over)
    return base


def loop_result(passed, attempts, gen, ver, surface=None, stop_reason=None):
    return {
        "passed": passed,
        "stop_reason": stop_reason if stop_reason is not None else ("passed" if passed else "max_attempts"),
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": ver,
        "surface_report": surface,
    }


def passing_loop():
    return loop_result(
        True,
        [attempt(1, "passed", overall="pass")],
        generation_result(files={"foo.py": "x = 1\n"}),
        report("pass", [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}]),
    )


def failing_verification_loop(ver):
    return loop_result(
        False,
        [attempt(1, "verification_failed", overall="fail")],
        generation_result(files={"foo.py": "x = 1\n"}),
        ver,
    )


def write_fake(root, slug, body, log, extra=""):
    module = slug.replace("-", "_")
    d = root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log)) + "\n" + extra + LOG_HELPER + body
    (d / (module + ".py")).write_text(source)


def make_repo(tmp_path, loop, lic=None):
    root = tmp_path / "repo"
    root.mkdir()
    log = tmp_path / "calls.log"
    comp = root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    lic = license_result() if lic is None else lic
    write_fake(root, "provenance-checker", PROVENANCE_CHECKER, log)
    write_fake(root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log)
    write_fake(root, "generation-loop", GENERATION_LOOP, log, extra="RESULT = " + repr(loop) + "\n")
    write_fake(root, "provenance-tracker", PROVENANCE_TRACKER, log)
    write_fake(root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log)
    write_fake(root, "license-scanner", LICENSE_SCANNER, log, extra="LICENSE = " + repr(lic) + "\n")
    write_fake(root, "secret-scanner", SECRET_SCANNER, log)
    write_fake(root, "provenance-writer", PROVENANCE_WRITER, log)
    write_fake(root, "spec-reviewer", SPEC_REVIEWER, log)
    return root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def run_text(root, capsys, extra=()):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(root)] + list(extra)
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_json_pass_with_flags(tmp_path, capsys):
    root, log = make_repo(tmp_path, passing_loop())
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--seed=2",
        "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    result = json.loads(out.strip())
    assert field(result, "blocked") is False
    calls = [c for c in read_log(log) if c["fn"] == "run_attempts"]
    assert len(calls) == 1
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 2
    assert calls[0]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_pass_with_separate_values(tmp_path, capsys):
    root, log = make_repo(tmp_path, passing_loop())
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model", "m", "--repo-root", str(root),
        "--format", "text",
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, capsys):
    loop = loop_result(
        False,
        [attempt(1, "generation_failed", error_category="empty_response", surface_ok=None, overall=None)],
        generation_result(model_call_error={"category": "empty_response", "message": "no files"}),
        None,
    )
    root, log = make_repo(tmp_path, loop)
    code, out = run_text(root, capsys)
    assert code == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, capsys):
    loop = loop_result(
        False,
        [attempt(1, "surface_failed", surface_ok=False, overall=None)],
        generation_result(files={"foo.py": "x = 1\n"}),
        None,
        surface={"ok": False, "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]},
    )
    root, log = make_repo(tmp_path, loop)
    code, out = run_text(root, capsys)
    assert code == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, capsys):
    ver = report("fail", [{
        "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "fail",
        "failure_origin": "test",
        "failure_detail": {"message": "test authoring failed: network: dropped"},
    }])
    root, log = make_repo(tmp_path, failing_verification_loop(ver))
    code, out = run_text(root, capsys)
    assert code == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual(tmp_path, capsys):
    ver = report("fail", [{
        "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {"message": "mismatch", "expected": ["a"], "actual": {"b", "a"}},
    }])
    root, log = make_repo(tmp_path, failing_verification_loop(ver))
    code, out = run_text(root, capsys, extra=["--format=json"])
    assert code == 1
    result = json.loads(out.strip())
    verification = field(result, "verification")
    criteria = field(verification, "criteria")
    assert criteria[0]["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, capsys):
    ver = report(
        "fail",
        [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}],
        mutation_score=None, mutation_threshold=None, mutation_mutants=None, mutation_killed=None,
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    root, log = make_repo(tmp_path, failing_verification_loop(ver))
    code, out = run_text(root, capsys)
    assert code == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_below_threshold_text(tmp_path, capsys):
    ver = report(
        "fail",
        [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}],
        mutation_score=0.6052631578947368, mutation_killed=23, mutation_mutants=38,
        mutation_threshold=0.8, mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    root, log = make_repo(tmp_path, failing_verification_loop(ver))
    code, out = run_text(root, capsys)
    assert code == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, capsys):
    ver = report("fail", [{
        "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": {"message": "expected 3, got 4"},
    }])
    root, log = make_repo(tmp_path, failing_verification_loop(ver))
    code, out = run_text(root, capsys)
    assert code == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_not_evaluated_text(tmp_path, capsys):
    root, log = make_repo(tmp_path, passing_loop(), lic=license_result(evaluated=False, reason="no-reference-corpus"))
    code, out = run_text(root, capsys)
    assert "license_scan not evaluated: no-reference-corpus" in out


@pytest.mark.parametrize("case", [
    "no-model", "unknown-component", "bad-seed", "bad-format", "unknown-arg", "wrong-verb", "model-last",
])
def test_usage_errors(tmp_path, capsys, case):
    root, log = make_repo(tmp_path, passing_loop())
    r = "--repo-root=" + str(root)
    argvs = {
        "no-model": ["generate", "comp-foo", r],
        "unknown-component": ["generate", "comp-nope", "--model=m", r],
        "bad-seed": ["generate", "comp-foo", "--model=m", "--seed=x", r],
        "bad-format": ["generate", "comp-foo", "--model=m", "--format=bogus", r],
        "unknown-arg": ["generate", "comp-foo", "--model=m", "--hotdocs-smoke-unknown", r],
        "wrong-verb": ["build", "comp-foo", "--model=m", r],
        "model-last": ["generate", "comp-foo", r, "--model"],
    }
    code = component_gate_runner.main(argvs[case])
    err = capsys.readouterr().err
    assert code == 2
    lines = err.splitlines()
    assert lines, "nothing printed to stderr"
    assert lines[0].startswith("usage error: ")
    assert read_log(log) == []