# hotdocs-criterion: sha256:250467fe39255648239540bf298ab72ea8ed1f2679a3856765576c4df863513a
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _log_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps([name, repr(args), repr(kwargs)]) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


LICENSE_SCAN = {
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

SECRET_SCAN = {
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_HASH = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}


def _verification_report(criteria):
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {c["covers"]: c["result"] for c in criteria},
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


def _impl_fail_report():
    return _verification_report([
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
         "result": "fail", "failure_origin": "implementation",
         "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2}},
    ])


def _test_fail_report():
    return _verification_report([
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
         "result": "fail", "failure_origin": "test",
         "failure_detail": {"message": "no sound test", "expected": None, "actual": None}},
        {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
         "result": "pass"},
    ])


def _generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": SPEC_HASH,
        "model": "m1",
        "prompt_version": "v12",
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


def _attempt(outcome, surface_ok, overall, error_category=None):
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


def _loop_result(outcome, report=None):
    if outcome == "generation_failed":
        gen = _generation_result(model_call_error={"category": "network", "message": "down"})
        return {
            "passed": False, "stop_reason": "not_retried",
            "attempts": [_attempt(outcome, None, None, "network")],
            "generation_result": gen, "verification_report": None,
            "surface_report": None,
        }
    if outcome == "refused":
        gen = _generation_result(refused="not allowed")
        return {
            "passed": False, "stop_reason": "refused",
            "attempts": [_attempt(outcome, None, None)],
            "generation_result": gen, "verification_report": None,
            "surface_report": None,
        }
    if outcome == "surface_failed":
        gen = _generation_result(files={"foo.py": "x = 1\n"})
        return {
            "passed": False, "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, False, None)],
            "generation_result": gen, "verification_report": None,
            "surface_report": {"ok": False, "findings": [
                {"kind": "dependency_name", "message": "bar has no baz"}]},
        }
    gen = _generation_result(files={"foo.py": "x = 1\n"})
    return {
        "passed": False, "stop_reason": "max_attempts",
        "attempts": [_attempt(outcome, True, "fail")],
        "generation_result": gen,
        "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }


def _setup(repo_root, log_path, loop_result):
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\n---\n\n# Foo\n"
    )
    for n in ("001", "002"):
        (comp / "requirements" / ("R-FOO-" + n + ".md")).write_text(
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** — Foo MUST work.\n")
        (comp / "acceptance" / ("AC-FOO-" + n + ".md")).write_text(
            "# AC-FOO-" + n + "\n\nCovers: R-FOO-" + n + "\nKind: generated-test\n")
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)

    pre = _log_prelude(log_path)

    _write(repo_root, "provenance-checker", pre +
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )

    _write(repo_root, "spec-reviewer", pre +
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
    )

    _write(repo_root, "spec-bundle-assembler", pre +
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(PARTS) + "}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )

    _write(repo_root, "generation-loop", pre +
        "import copy\n"
        "RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, model)\n"
        "    return copy.deepcopy(RESULT)\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )

    _write(repo_root, "provenance-tracker", pre +
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    )

    _write(repo_root, "verifier-orchestrator", pre +
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(_impl_fail_report()) + "\n"
    )

    _write(repo_root, "license-scanner", pre +
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_SCAN["gate_version"]) + "\n"
    )

    _write(repo_root, "secret-scanner", pre +
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_SCAN["gate_version"]) + "\n"
    )

    _write(repo_root, "provenance-writer", pre +
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id)\n"
        "    return {}\n"
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)[0] for line in log_path.read_text().splitlines() if line.strip()]


def _run(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path, loop_result)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")
    return result, _calls(log_path)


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
    report = _impl_fail_report() if outcome == "verification_failed" else None
    result, calls = _run(tmp_path, _loop_result(outcome, report))
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_verification_failed_with_only_test_origin_failures_is_test_authoring_failed(tmp_path):
    result, calls = _run(tmp_path, _loop_result("verification_failed", _test_fail_report()))
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"