# hotdocs-criterion: sha256:51f4239812d1d8d0fb86c950e0b2a6afe2600d3671ac55016c478b70b4c15942
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def log_line_src(log_path):
    return (
        "import json as _json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(_json.dumps([name] + [repr(a) for a in args]) + '\\n')\n"
    )


def license_result():
    return {
        "component_id": "comp-foo",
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


def secret_result():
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


def generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files if files is not None else {},
        "model_call_error": model_call_error,
        "refused": refused,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def verification_report(criteria):
    req = {}
    for c in criteria:
        req[c["covers"]] = "fail" if c["result"] == "fail" else "pass"
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": req,
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def failed_criterion(cid, covers, origin):
    return {
        "id": cid,
        "covers": covers,
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": origin,
        "failure_detail": {"message": "check failed", "expected": 1, "actual": 2},
    }


def passed_criterion(cid, covers):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def attempt_entry(outcome, error_category=None, surface_ok=None, overall=None, failed=None):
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


def loop_result_for(outcome, report=None):
    if outcome == "generation_failed":
        err = {"category": "truncated_response", "message": "reply was cut off"}
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [attempt_entry(outcome, error_category="truncated_response")],
            "generation_result": generation_result(model_call_error=err),
            "verification_report": None,
            "surface_report": None,
        }
    if outcome == "refused":
        return {
            "passed": False,
            "stop_reason": "refused",
            "attempts": [attempt_entry(outcome)],
            "generation_result": generation_result(refused="spec not generatable"),
            "verification_report": None,
            "surface_report": None,
        }
    if outcome == "surface_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [attempt_entry(outcome, surface_ok=False)],
            "generation_result": generation_result(files={"foo.py": "x = 1\n"}),
            "verification_report": None,
            "surface_report": {
                "ok": False,
                "findings": [{"kind": "import_error", "message": "foo.py does not import"}],
            },
        }
    if outcome == "verification_failed":
        if report is None:
            report = verification_report(
                [failed_criterion("AC-FOO-001", "R-FOO-001", "implementation")]
            )
        failed = sorted(
            c["covers"] for c in report["criteria"] if c["result"] == "fail"
        )
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [attempt_entry(outcome, surface_ok=True, overall="fail", failed=failed)],
            "generation_result": generation_result(files={"foo.py": "x = 1\n"}),
            "verification_report": report,
            "surface_report": {"ok": True, "findings": []},
        }
    raise AssertionError(outcome)


def build_repo(repo_root, loop_result):
    log_path = repo_root.parent / (repo_root.name + "-calls.log")
    config_path = repo_root.parent / (repo_root.name + "-loop.json")
    config_path.write_text(json.dumps(loop_result), encoding="utf-8")
    head = log_line_src(log_path)
    gen = repo_root / "gen"

    write(
        gen / "provenance-checker" / "provenance_checker.py",
        head
        + "from types import SimpleNamespace\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "        gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                       'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                       'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v1'},\n"
        "        assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': 'spec',\n"
        "            'interface': 'iface', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    write(
        gen / "generation-loop" / "generation_loop.py",
        head
        + "_CONFIG = " + repr(str(config_path)) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, model)\n"
        "    with open(_CONFIG, encoding='utf-8') as fh:\n"
        "        return _json.load(fh)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id)\n"
        "    return []\n",
    )

    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [], 'mutation_score': None,\n"
        "            'mutation_error': None, 'mutation_threshold': None, 'mutation_mutants': None,\n"
        "            'mutation_killed': None, 'mutation_survivors': [], 'assets': [], 'drivers': [],\n"
        "            'overall': 'pass'}\n",
    )

    write(
        gen / "license-scanner" / "license_scanner.py",
        head
        + "_RESULT = " + repr(license_result()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return dict(_RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return _RESULT['gate_version']\n",
    )

    write(
        gen / "secret-scanner" / "secret_scanner.py",
        head
        + "_RESULT = " + repr(secret_result()) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return dict(_RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = dict(_RESULT)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return _RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write(
        gen / "provenance-writer" / "provenance_writer.py",
        head
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id)\n"
        "    return {}\n",
    )

    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        head
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return log_path


def logged_names(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)[0] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_repo(repo_root, loop_result)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    assert "run_attempts" in logged_names(log_path)
    return result


@pytest.mark.parametrize(
    "outcome, reason",
    [
        ("generation_failed", "model_call_error"),
        ("surface_failed", "surface_check_failed"),
        ("verification_failed", "verification_failed"),
        ("refused", "refused"),
    ],
)
def test_block_reason_from_last_attempt_outcome(tmp_path, outcome, reason):
    result = run(tmp_path, loop_result_for(outcome))
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_only_test_origin_failures_give_test_authoring_failed(tmp_path):
    report = verification_report(
        [
            failed_criterion("AC-FOO-001", "R-FOO-001", "test"),
            passed_criterion("AC-FOO-002", "R-FOO-002"),
        ]
    )
    result = run(tmp_path, loop_result_for("verification_failed", report))
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"