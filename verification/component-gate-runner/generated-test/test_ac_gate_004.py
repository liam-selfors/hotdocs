# hotdocs-criterion: sha256:1346b621769357400d3807ee65eee48eb9a7bf87eb4c5e4c55c8eb2786d2c411
import json
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-foo"
MODEL = "m1"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    entry = {'call': name, 'args': [repr(a) for a in args],\n"
        "             'kwargs': dict((k, repr(v)) for k, v in kwargs.items())}\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
    )


def _license_scan_source():
    return (
        "def _result(component_id):\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id, repo_root)\n"
        "    return _result(component_id)\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', repo_root)\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )


def _secret_scan_source():
    return (
        "def _result(scope):\n"
        "    return {'scope': scope,\n"
        "            'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root)\n"
        "    return _result('full')\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', paths, repo_root)\n"
        "    return _result('precommit')\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', repo_root)\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def propose(repo_root):\n"
        "    _log('propose', repo_root)\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _provenance_checker_source():
    return (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:def', 'dependency_code': 'sha256:012'},\n"
        "        gate_versions={'compiler': 'criterion-compiler@1.0.0',\n"
        "                       'generated_test': 'generated_test@1.0.0',\n"
        "                       'verifier': 'verifier-orchestrator@5.0.0',\n"
        "                       'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                       'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "                       'generator': 'generator@3.0.0+v11'},\n"
        "        assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id, repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def _assembler_source():
    return (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:def', 'dependency_code': 'sha256:012'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    )


def _generation_loop_source(scenario_path):
    return (
        "SCENARIO = " + repr(str(scenario_path)) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id, bundle, repo_root, model, mode=mode,\n"
        "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,\n"
        "         llm_backend=llm_backend, allow_unisolated_exec=allow_unisolated_exec)\n"
        "    with open(SCENARIO, encoding='utf-8') as f:\n"
        "        return json.load(f)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed, repo_root, llm_backend)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )


def _tracker_source():
    return (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, generation_result, verification_report, spec_bundle_hash, repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id, repo_root)\n"
        "    return []\n"
    )


def _verifier_source(report):
    return (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = json.loads(" + repr(json.dumps(report)) + ")\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id, repo_root)\n"
        "    return REPORT\n"
    )


def _writer_source():
    return (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id, inputs, repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id, inputs, repo_root)\n"
        "    return None\n"
    )


def _reviewer_source():
    return (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id, repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets, repo_root)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _verification_report(criteria):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": dict(
            (c["covers"], "fail" if c["result"] == "fail" else "pass") for c in criteria
        ),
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


def _failed_criterion(cid, covers, origin):
    return {
        "id": cid,
        "covers": covers,
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": origin,
        "failure_detail": {"message": cid + " failed", "expected": 1, "actual": 2},
    }


def _passed_criterion(cid, covers):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def _generation_result(files, model_call_error=None, refused=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:abc",
        "model": MODEL,
        "prompt_version": "v11",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": refused,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _attempt(outcome, surface_ok, overall, error_category):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": ["R-FOO-001"] if outcome == "verification_failed" else [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _loop_result(outcome, report):
    files = {"foo.py": "def run():\n    return 1\n"}
    surface_report = None
    if outcome == "generation_failed":
        gen = _generation_result({}, model_call_error={"category": "auth", "message": "bad key"})
        attempt = _attempt(outcome, None, None, "auth")
        stop = "not_retried"
    elif outcome == "refused":
        gen = _generation_result({}, refused="spec refused")
        attempt = _attempt(outcome, None, None, None)
        stop = "refused"
    elif outcome == "surface_failed":
        gen = _generation_result(files)
        surface_report = {
            "ok": False,
            "findings": [{"kind": "import_error", "message": "foo.py does not import"}],
        }
        attempt = _attempt(outcome, False, None, None)
        stop = "max_attempts"
    else:
        gen = _generation_result(files)
        surface_report = {"ok": True, "findings": []}
        attempt = _attempt(outcome, True, "fail", None)
        stop = "max_attempts"
    return {
        "passed": False,
        "stop_reason": stop,
        "attempts": [attempt],
        "generation_result": gen,
        "verification_report": report,
        "surface_report": surface_report,
    }


def _build_repo(repo_root, loop_result, report):
    log_path = repo_root / "calls.log"
    scenario_path = repo_root / "scenario.json"
    scenario_path.write_text(json.dumps(loop_result), encoding="utf-8")
    header = _header(log_path)

    gen = repo_root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", header + _provenance_checker_source())
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + _assembler_source())
    _write(gen / "generation-loop" / "generation_loop.py", header + _generation_loop_source(scenario_path))
    _write(gen / "provenance-tracker" / "provenance_tracker.py", header + _tracker_source())
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header + _verifier_source(report if report is not None else _verification_report([])),
    )
    _write(gen / "license-scanner" / "license_scanner.py", header + _license_scan_source())
    _write(gen / "secret-scanner" / "secret_scanner.py", header + _secret_scan_source())
    _write(gen / "provenance-writer" / "provenance_writer.py", header + _writer_source())
    _write(gen / "spec-reviewer" / "spec_reviewer.py", header + _reviewer_source())

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n"
        "# Foo\n\n## Purpose\n\nA fixture component.\n",
    )
    _write(comp / "requirements" / "R-FOO-001.md", "# R-FOO-001\n\n**R-FOO-001** — Foo MUST run.\n")
    _write(comp / "requirements" / "R-FOO-002.md", "# R-FOO-002\n\n**R-FOO-002** — Foo MUST stop.\n")
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen run is called\nThen it returns 1\n```\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen stop is called\nThen it returns 0\n```\n",
    )
    return log_path


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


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
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = None
    if outcome == "verification_failed":
        report = _verification_report([_failed_criterion("AC-FOO-001", "R-FOO-001", "implementation")])
    loop_result = _loop_result(outcome, report)
    log_path = _build_repo(repo_root, loop_result, report)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_all_failures_from_tests_give_test_authoring_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _verification_report(
        [
            _failed_criterion("AC-FOO-001", "R-FOO-001", "test"),
            _passed_criterion("AC-FOO-002", "R-FOO-002"),
        ]
    )
    loop_result = _loop_result("verification_failed", report)
    log_path = _build_repo(repo_root, loop_result, report)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"