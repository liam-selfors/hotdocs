# hotdocs-criterion: sha256:49fbd801c6bf7ef63b03d1e8078d936641981c0ba8739af4c67bf3e2c395977f
"""AC-GATE-004: a loop that did not pass is blocked, with block_reason
taken from the last attempt's outcome (R-GATE-004)."""

import json
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-foo"
SPEC_HASH = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, args):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': args}, default=repr) + '\\n')\n"
        "\n"
    )


def _write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def _license_scan():
    return {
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


def _secret_scan():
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


def _generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_HASH,
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files or {},
        "model_call_error": model_call_error,
        "refused": refused,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _verification_report(criteria, requirement_results):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": requirement_results,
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
        "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
        "failure_origin": origin,
    }


def _attempt(outcome, error_category=None, surface_ok=None, overall=None, failed=None):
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


def _loop_result(outcome, origin_case):
    files = {"foo.py": "def f():\n    return 1\n"}
    impl_report = _verification_report(
        [_failed_criterion("AC-FOO-001", "R-FOO-001", "implementation")],
        {"R-FOO-001": "fail"},
    )
    if origin_case == "test":
        report = _verification_report(
            [
                _failed_criterion("AC-FOO-001", "R-FOO-001", "test"),
                {"id": "AC-FOO-002", "covers": "R-FOO-002",
                 "kind": "generated-test", "result": "pass"},
            ],
            {"R-FOO-001": "fail", "R-FOO-002": "pass"},
        )
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt("verification_failed", surface_ok=True,
                                  overall="fail", failed=["R-FOO-001"])],
            "generation_result": _generation_result(files=files),
            "verification_report": report,
            "surface_report": {"ok": True, "findings": []},
        }
    if outcome == "generation_failed":
        return {
            "passed": False,
            "stop_reason": "not_retried",
            "attempts": [_attempt("generation_failed", error_category="network")],
            "generation_result": _generation_result(
                model_call_error={"category": "network", "message": "down"}),
            "verification_report": None,
            "surface_report": None,
        }
    if outcome == "surface_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt("surface_failed", surface_ok=False)],
            "generation_result": _generation_result(files=files),
            "verification_report": None,
            "surface_report": {"ok": False, "findings": [
                {"kind": "import_error", "message": "cannot import foo"}]},
        }
    if outcome == "verification_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt("verification_failed", surface_ok=True,
                                  overall="fail", failed=["R-FOO-001"])],
            "generation_result": _generation_result(files=files),
            "verification_report": impl_report,
            "surface_report": {"ok": True, "findings": []},
        }
    if outcome == "refused":
        return {
            "passed": False,
            "stop_reason": "refused",
            "attempts": [_attempt("refused")],
            "generation_result": _generation_result(refused="policy"),
            "verification_report": None,
            "surface_report": None,
        }
    raise AssertionError(outcome)


def _build_repo(repo_root, log_path, loop_result):
    h = _header(log_path)

    _write_module(repo_root, "provenance-checker", h + (
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "    def __getitem__(self, k):\n"
        "        return self.__dict__[k]\n"
        "    def get(self, k, d=None):\n"
        "        return self.__dict__.get(k, d)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id, str(repo_root)])\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id, str(repo_root)])\n"
        "    return _Obj(spec_bundle_hash=" + repr(SPEC_HASH) + ",\n"
        "                spec_bundle_parts={'spec': 'sha256:1', 'dependency_code': 'sha256:2'},\n"
        "                gate_versions={'compiler': 'c@1', 'generated_test': 'g@1',\n"
        "                               'verifier': 'v@1', 'license_scanner': 'l@1',\n"
        "                               'secret_scanner': 's@1', 'generator': 'gen@1+v1'},\n"
        "                assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id, spec_bundle_hash])\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write_module(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id])\n"
        "    return []\n"
    ))

    _write_module(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id, mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id])\n"
        "    raise PreconditionFailure('not used')\n"
    ))

    _write_module(repo_root, "generation-loop", h + (
        "LOOP_RESULT = " + repr(json.dumps(loop_result)) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', [component_id, model])\n"
        "    return json.loads(LOOP_RESULT)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model, seed])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'skipped', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write_module(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id])\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write_module(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', [component_id])\n"
        "    raise AssertionError('verify must not be called on this path')\n"
    ))

    _write_module(repo_root, "license-scanner", h + (
        "RESULT = " + repr(json.dumps(_license_scan())) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', [component_id])\n"
        "    return json.loads(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write_module(repo_root, "secret-scanner", h + (
        "RESULT = " + repr(json.dumps(_secret_scan())) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', [])\n"
        "    return json.loads(RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', [])\n"
        "    return json.loads(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_module(repo_root, "provenance-writer", h + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', [component_id])\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', [component_id])\n"
        "    return None\n"
    ))


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def _run(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, loop_result)
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")
    calls = _calls(log_path)
    # The run really went through the faked loop as a provenance miss.
    assert "check_provenance" in calls
    assert "run_attempts" in calls
    return result


@pytest.mark.parametrize(
    "outcome,reason",
    [
        ("generation_failed", "model_call_error"),
        ("surface_failed", "surface_check_failed"),
        ("verification_failed", "verification_failed"),
        ("refused", "refused"),
    ],
)
def test_block_reason_from_last_attempt_outcome(tmp_path, outcome, reason):
    result = _run(tmp_path, _loop_result(outcome, "implementation"))
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_verification_failed_with_only_test_origin_failures_is_test_authoring_failed(tmp_path):
    result = _run(tmp_path, _loop_result("verification_failed", "test"))
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"