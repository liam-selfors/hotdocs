# hotdocs-criterion: sha256:e4c61fff1c8dcb379d6e643cc35c7f399618956cbee5035b3246f315ec1f88ab
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    entry = {'fn': fn}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=repr))\n"
    "        fh.write(chr(10))\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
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
    "            'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "            'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
    "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}}\n"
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
    "    return LOOP_RESULT\n"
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
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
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
    "    return VERIFY_RESULT\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return LICENSE_RESULT\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('license_gate_version')\n"
    "    return LICENSE_RESULT['gate_version']\n"
)

SECRET_SCANNER = (
    "SECRET_RESULT = {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "                 'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "                 'unused_allowlist_entries': [], 'notified': False,\n"
    "                 'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return SECRET_RESULT\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return SECRET_RESULT\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    _log('secret_gate_version')\n"
    "    return SECRET_RESULT['gate_version']\n"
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


def report(overall="pass", criteria=None, mutation_score=0.92, mutation_error=None,
           mutation_threshold=0.8, mutation_mutants=25, mutation_killed=23,
           mutation_survivors=None):
    if criteria is None:
        criteria = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}]
    requirement_results = {}
    for c in criteria:
        requirement_results[c["covers"]] = "pass" if c["result"] == "pass" else "fail"
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
        "mutation_score": mutation_score,
        "mutation_error": mutation_error,
        "mutation_threshold": mutation_threshold,
        "mutation_mutants": mutation_mutants,
        "mutation_killed": mutation_killed,
        "mutation_survivors": [] if mutation_survivors is None else mutation_survivors,
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "3" * 64, "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": overall,
    }


def gen_result(files=None, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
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


def attempt(number, outcome, error_category=None, surface_ok=True, overall=None, failed=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [] if failed is None else failed,
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def loop_result(passed, stop_reason, attempts, generation_result, verification_report, surface_report):
    return {
        "passed": passed,
        "stop_reason": stop_reason,
        "attempts": attempts,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": surface_report,
    }


def passing_loop():
    return loop_result(
        True, "passed",
        [{"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
          "surface_ok": True, "overall": "pass", "failed_requirements": [],
          "transcript_sha256": None, "reauthored_tests": []}],
        gen_result(files={"foo.py": "X = 1\n"}),
        report(),
        {"ok": True, "findings": []},
    )


def failing_verification_loop(rep):
    return loop_result(
        False, "max_attempts",
        [attempt(1, "verification_failed", overall=rep["overall"], failed=["R-FOO-001"])],
        gen_result(files={"foo.py": "X = 1\n"}),
        rep,
        {"ok": True, "findings": []},
    )


def license_result(evaluated=True, reason=None):
    if evaluated:
        return {
            "component_id": "comp-foo",
            "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
            "evaluated": True, "reason": None,
            "similarity_score": 0.1, "block_threshold": 0.7, "blocked": False,
            "matches": [], "notified": False, "notification_delivery_error": None,
            "cache_hit": False,
        }
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-" + reason,
        "evaluated": False, "reason": reason,
        "similarity_score": None, "block_threshold": None, "blocked": False,
        "matches": [], "notified": False, "notification_delivery_error": None,
        "cache_hit": False,
    }


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def setup_repo(tmp_path, loop, lic=None, verify_result=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    if lic is None:
        lic = license_result()
    if verify_result is None:
        verify_result = report()
    header = "LOG = " + repr(str(log)) + "\n" + COMMON
    write_module(repo_root, "provenance-checker", header + PROVENANCE_CHECKER)
    write_module(repo_root, "spec-bundle-assembler", header + SPEC_BUNDLE_ASSEMBLER)
    write_module(repo_root, "generation-loop",
                 header + "LOOP_RESULT = " + repr(loop) + "\n\n" + GENERATION_LOOP)
    write_module(repo_root, "provenance-tracker", header + PROVENANCE_TRACKER)
    write_module(repo_root, "verifier-orchestrator",
                 header + "VERIFY_RESULT = " + repr(verify_result) + "\n\n" + VERIFIER_ORCHESTRATOR)
    write_module(repo_root, "license-scanner",
                 header + "LICENSE_RESULT = " + repr(lic) + "\n\n" + LICENSE_SCANNER)
    write_module(repo_root, "secret-scanner", header + SECRET_SCANNER)
    write_module(repo_root, "provenance-writer", header + PROVENANCE_WRITER)
    write_module(repo_root, "spec-reviewer", header + SPEC_REVIEWER)
    return repo_root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_main(argv):
    return component_gate_runner.main(argv)


def test_json_output_passes_model_seed_and_retry_feedback(tmp_path, monkeypatch, capsys):
    repo_root, log = setup_repo(tmp_path, passing_loop())
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--seed=2",
                   "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=" + str(repo_root),
                   "--format=json"])
    out = capsys.readouterr().out
    assert rc == 0
    doc = json.loads(out.strip())
    assert doc["blocked"] is False
    calls = [c for c in read_log(log) if c["fn"] == "run_attempts"]
    assert len(calls) == 1
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 2
    assert calls[0]["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_output_with_separate_flag_values(tmp_path, monkeypatch, capsys):
    repo_root, log = setup_repo(tmp_path, passing_loop())
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model", "m", "--repo-root",
                   str(repo_root), "--format", "text"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out
    calls = [c for c in read_log(log) if c["fn"] == "run_attempts"]
    assert len(calls) == 1
    assert calls[0]["model"] == "m"


def test_model_call_error_text(tmp_path, monkeypatch, capsys):
    loop = loop_result(
        False, "not_retried",
        [attempt(1, "generation_failed", error_category="empty_response", surface_ok=None)],
        gen_result(files={}, model_call_error={"category": "empty_response", "message": "no files"}),
        None,
        None,
    )
    repo_root, log = setup_repo(tmp_path, loop)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, monkeypatch, capsys):
    loop = loop_result(
        False, "max_attempts",
        [attempt(1, "surface_failed", surface_ok=False)],
        gen_result(files={"static/a.js": "export const a = 1;\n"}),
        None,
        {"ok": False, "findings": [{"kind": "asset_name_missing",
                                    "message": "static/a.js: no interface file"}]},
    )
    repo_root, log = setup_repo(tmp_path, loop)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                   "result": "fail", "failure_origin": "test",
                   "failure_detail": {"message": "test authoring failed: network: dropped"}}],
    )
    repo_root, log = setup_repo(tmp_path, failing_verification_loop(rep), verify_result=rep)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual_to_sorted_list(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                   "result": "fail", "failure_origin": "implementation",
                   "failure_detail": {"message": "sets differ", "expected": ["a"],
                                      "actual": {"b", "a"}}}],
    )
    repo_root, log = setup_repo(tmp_path, failing_verification_loop(rep), verify_result=rep)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root),
                   "--format=json"])
    out = capsys.readouterr().out
    assert rc == 1
    doc = json.loads(out.strip())
    assert doc["blocked"] is True
    crit = doc["verification"]["criteria"][0]
    assert crit["failure_detail"]["actual"] == ["a", "b"]


def test_mutation_error_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        mutation_score=None, mutation_threshold=None, mutation_mutants=None,
        mutation_killed=None, mutation_survivors=[],
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    repo_root, log = setup_repo(tmp_path, failing_verification_loop(rep), verify_result=rep)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_score_below_threshold_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}],
        mutation_score=0.6052631578947368, mutation_killed=23, mutation_mutants=38,
        mutation_threshold=0.8, mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    loop = loop_result(
        False, "mutation",
        [attempt(1, "verification_failed", overall="fail")],
        gen_result(files={"foo.py": "X = 1\n"}),
        rep,
        {"ok": True, "findings": []},
    )
    repo_root, log = setup_repo(tmp_path, loop, verify_result=rep)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, monkeypatch, capsys):
    rep = report(
        overall="fail",
        criteria=[{"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled",
                   "result": "fail", "failure_origin": "implementation",
                   "failure_detail": {"message": "expected 3, got 4"}}],
    )
    repo_root, log = setup_repo(tmp_path, failing_verification_loop(rep), verify_result=rep)
    monkeypatch.chdir(repo_root)
    rc = run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_scan_not_evaluated_text(tmp_path, monkeypatch, capsys):
    repo_root, log = setup_repo(tmp_path, passing_loop(),
                                lic=license_result(evaluated=False, reason="no-reference-corpus"))
    monkeypatch.chdir(repo_root)
    run_main(["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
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


@pytest.mark.parametrize("name,build", USAGE_CASES, ids=[c[0] for c in USAGE_CASES])
def test_usage_errors(name, build, tmp_path, monkeypatch, capsys):
    repo_root, log = setup_repo(tmp_path, passing_loop())
    monkeypatch.chdir(repo_root)
    rc = run_main(build(str(repo_root)))
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, "expected a usage error on stderr"
    assert lines[0].startswith("usage error: ")
    assert read_log(log) == []