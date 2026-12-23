# hotdocs-criterion: sha256:1789b18400a61352e4d307d482fd583446eb25d57ebb17c846add15807568ea7
import json
from pathlib import Path

import component_gate_runner


F = "run(a) is documented, but gen/foo/foo.py defines run(a, repo_root)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_fn(log_path):
    return (
        "import json as _json\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(_json.dumps({'call': name, 'args': [repr(a) for a in args], "
        "'kwargs': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
    )


def _report(with_drift):
    report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": bool(with_drift),
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 4,
        "mutation_killed": 4,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }
    if with_drift:
        report["interface_drift_findings"] = [F]
    return report


def _build_repo(repo_root, with_drift):
    log = repo_root / "calls.log"
    logfn = _log_fn(log)

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    parts = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        logfn
        + "from types import SimpleNamespace\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return SimpleNamespace(spec_bundle_hash='sha256:abc', spec_bundle_parts=" + repr(parts)
        + ", gate_versions=" + repr(gate_versions) + ", assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None, "
        "'license_scan': None, 'secret_scan': None, 'environment_changes': [], "
        "'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None, "
        "'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        logfn
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '', "
        "'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, "
        "'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None, 'spec_bundle_parts': "
        + repr(parts) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', "
        "'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', "
        "'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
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
    attempt = {
        "number": 1,
        "outcome": "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "fail",
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
    _write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        logfn
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', "
        "'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, "
        "retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, repo_root, model, mode=mode, max_attempts=max_attempts)\n"
        "    return {'passed': False, 'stop_reason': 'repeated_failure', 'attempts': [" + repr(attempt) + "], "
        "'generation_result': " + repr(generation_result) + ", "
        "'verification_report': " + repr(_report(with_drift)) + ", 'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        logfn
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id, "
        "'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, "
        "'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, "
        "rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, "
        "'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n",
    )

    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        logfn
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return " + repr(_report(with_drift)) + "\n",
    )

    license_result = {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        logfn
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return " + repr(license_result) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(license_result["gate_version"]) + "\n",
    )

    secret_result = {
        "scope": "full",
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
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        logfn
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return " + repr(secret_result) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', paths, repo_root)\n"
        "    return " + repr(secret_result) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        repo_root / "gen" / "provenance-writer" / "provenance_writer.py",
        logfn
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id, repo_root)\n"
        "    return {}\n",
    )

    _write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        logfn
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], "
        "'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )
    return log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line)["call"] for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_interface_drift_finding_printed_once(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, with_drift=True)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out

    assert "run_attempts" in _calls(log)
    assert code == 1
    lines = out.splitlines()
    assert lines.count("interface drift: " + F) == 1, out


def test_no_interface_drift_line_without_findings(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, with_drift=False)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out

    assert "run_attempts" in _calls(log)
    assert code == 1
    assert not any(line.startswith("interface drift:") for line in out.splitlines()), out