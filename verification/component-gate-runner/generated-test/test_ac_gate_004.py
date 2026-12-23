# hotdocs-criterion: sha256:106487355496885cf4d7cf0e2617eed2308440f24dcad386d82fee800c7345d0
"""AC-GATE-004: a loop that did not pass is blocked, block_reason from the
last attempt's outcome (R-GATE-004)."""

from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prelude(log_path):
    return (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
    )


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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}


def _verification_report(criteria):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": {
            c["covers"]: ("fail" if c["result"] == "fail" else "pass") for c in criteria
        },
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
        "failure_detail": {"message": "assertion failed", "expected": 1, "actual": 2},
        "failure_origin": origin,
    }


def _passed_criterion(cid, covers):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def _generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": "m1",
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


def _attempt(outcome, error_category=None, surface_ok=None, overall=None, failed=None):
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


def _loop_result(outcome, verification_report_when_ran):
    files = {"foo.py": "def x():\n    return 1\n"}
    if outcome == "generation_failed":
        error = {"category": "network", "message": "connection reset"}
        return {
            "passed": False,
            "stop_reason": "not_retried",
            "attempts": [_attempt("generation_failed", error_category="network")],
            "generation_result": _generation_result(model_call_error=error),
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
            "surface_report": {
                "ok": False,
                "findings": [{"kind": "import_error", "message": "foo.py does not import"}],
            },
        }
    if outcome == "verification_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt("verification_failed", surface_ok=True, overall="fail",
                                  failed=["R-FOO-001"])],
            "generation_result": _generation_result(files=files),
            "verification_report": verification_report_when_ran,
            "surface_report": {"ok": True, "findings": []},
        }
    if outcome == "refused":
        return {
            "passed": False,
            "stop_reason": "refused",
            "attempts": [_attempt("refused")],
            "generation_result": _generation_result(refused="no model configured"),
            "verification_report": None,
            "surface_report": None,
        }
    raise AssertionError("unknown outcome " + outcome)


def _write_fixture(repo_root, log_path, loop_result):
    prelude = _log_prelude(log_path)
    gen = repo_root / "gen"

    # Minimal component spec, so the component's criteria can be read.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\nsealed: true\nsource_path: legacy/foo/\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )
    for n in ("001", "002"):
        _write(
            repo_root / "specs" / "components" / "foo" / "requirements" / ("R-FOO-" + n + ".md"),
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** — foo MUST work.\n",
        )
        _write(
            repo_root / "specs" / "components" / "foo" / "acceptance" / ("AC-FOO-" + n + ".md"),
            "# AC-FOO-" + n + "\n\nCovers: R-FOO-" + n + "\nKind: generated-test\n\n"
            "```gherkin\nGiven foo\nWhen x is called\nThen it returns 1\n```\n",
        )

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        for k, v in kw.items():\n"
        "            setattr(self, k, v)\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k, default)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Obj(spec_bundle_hash=" + repr(SPEC_BUNDLE_HASH) + ",\n"
        "                spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS) + ",\n"
        "                gate_versions=" + repr(GATE_VERSIONS) + ",\n"
        "                assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                         'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                         'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
        "                drivers=[])\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id,\n"
        "            'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'interface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': ''}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        prelude
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "LOOP_RESULT = " + repr(loop_result) + "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return LOOP_RESULT\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prelude
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
        "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'overall': 'pass'}\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    result = dict(" + repr(SECRET_RESULT) + ")\n"
        "    result['scope'] = 'precommit'\n"
        "    return result\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
        "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
        "            'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )


def _run(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_fixture(repo_root, log_path, loop_result)
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")
    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    return result, calls


IMPLEMENTATION_FAIL_REPORT = _verification_report(
    [_failed_criterion("AC-FOO-001", "R-FOO-001", "implementation")]
)


@pytest.mark.parametrize(
    "outcome,reason",
    [
        ("generation_failed", "model_call_error"),
        ("surface_failed", "surface_check_failed"),
        ("verification_failed", "verification_failed"),
        ("refused", "refused"),
    ],
)
def test_failed_loop_is_blocked_with_reason_from_last_outcome(tmp_path, outcome, reason):
    loop_result = _loop_result(outcome, IMPLEMENTATION_FAIL_REPORT)
    result, calls = _run(tmp_path, loop_result)

    assert "check_provenance" in calls
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason
    if reason == "model_call_error":
        assert field(result, "model_call_error") == {
            "category": "network",
            "message": "connection reset",
        }


def test_verification_failed_with_only_test_origin_failures_is_test_authoring_failed(tmp_path):
    report = _verification_report(
        [
            _failed_criterion("AC-FOO-001", "R-FOO-001", "test"),
            _passed_criterion("AC-FOO-002", "R-FOO-002"),
        ]
    )
    loop_result = _loop_result("verification_failed", report)
    result, calls = _run(tmp_path, loop_result)

    assert "check_provenance" in calls
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"