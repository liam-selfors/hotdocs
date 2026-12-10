# hotdocs-criterion: sha256:909f1787131d896876cc9846b4603cb3f2ca87a1bd6cfa28c4b437d63f3356d6
import json
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_HASH = "sha256:" + "a" * 64
SPEC_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

LICENSE_RESULT = {
    "component_id": COMPONENT_ID,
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


def _generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_HASH,
        "model": "m",
        "prompt_version": "v11",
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


def _report(criteria, requirement_results):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
        "interface_drift": False,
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


def _impl_fail_report():
    return _report(
        [
            {
                "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                "result": "fail", "failure_origin": "implementation",
                "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
            }
        ],
        {"R-FOO-001": "fail"},
    )


def _test_fail_report():
    return _report(
        [
            {
                "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                "result": "fail", "failure_origin": "test",
                "failure_detail": {"message": "no sound test could run", "expected": None, "actual": None},
            },
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
        ],
        {"R-FOO-001": "fail", "R-FOO-002": "pass"},
    )


def _attempt(outcome, overall=None, surface_ok=None, error_category=None, failed=None):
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


def _loop_result(outcome, report_kind="implementation"):
    files = {"foo.py": "X = 1\n"}
    if outcome == "generation_failed":
        gen = _generation_result(model_call_error={"category": "network", "message": "connection reset"})
        return {
            "passed": False, "stop_reason": "not_retried",
            "attempts": [_attempt(outcome, error_category="network")],
            "generation_result": gen, "verification_report": None, "surface_report": None,
        }
    if outcome == "refused":
        gen = _generation_result(refused="spec bundle refused")
        return {
            "passed": False, "stop_reason": "refused",
            "attempts": [_attempt(outcome)],
            "generation_result": gen, "verification_report": None, "surface_report": None,
        }
    if outcome == "surface_failed":
        gen = _generation_result(files=files)
        return {
            "passed": False, "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, surface_ok=False)],
            "generation_result": gen, "verification_report": None,
            "surface_report": {
                "ok": False,
                "findings": [{"kind": "dependency_name", "message": "bar has no fetch_all, which the candidate uses"}],
            },
        }
    # verification_failed
    gen = _generation_result(files=files)
    report = _impl_fail_report() if report_kind == "implementation" else _test_fail_report()
    return {
        "passed": False, "stop_reason": "max_attempts",
        "attempts": [_attempt(outcome, surface_ok=True, overall="fail", failed=["R-FOO-001"])],
        "generation_result": gen, "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }


def _build_repo(repo_root, log_path, loop_result):
    spec_dir = repo_root / "specs" / "components" / "foo"
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\ndepends_on: []\n---\n\n# Foo\n"
    )
    pre = _prelude(log_path)

    _write(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key(spec_bundle_hash=" + repr(SPEC_HASH) + ", spec_bundle_parts=" + repr(SPEC_PARTS)
        + ", gate_versions=" + repr(GATE_VERSIONS) + ", assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},\n"
        "            'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", pre + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "_RESULT = " + repr(loop_result) + "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model)\n"
        "    return _RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "_REPORT = " + repr(_impl_fail_report()) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return _REPORT\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "_RESULT = " + repr(LICENSE_RESULT) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return _RESULT\n"
        "def gate_version(repo_root):\n"
        "    return _RESULT['gate_version']\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "_RESULT = " + repr(SECRET_RESULT) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return _RESULT\n"
        "def gate_version(repo_root):\n"
        "    return _RESULT['gate_version']\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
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
    ))


def _calls(log_path):
    if not Path(log_path).exists():
        return []
    return [json.loads(line)["call"] for line in Path(log_path).read_text().splitlines() if line.strip()]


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
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, _loop_result(outcome, "implementation"))

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = _calls(log_path)
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_all_failures_test_origin_gives_test_authoring_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, _loop_result("verification_failed", "test"))

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = _calls(log_path)
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"