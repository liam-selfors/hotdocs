# hotdocs-criterion: sha256:24437513cdae77f34f05389fe8e2d4e2f523ae5f5f7e6814477ff96c790ca347
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"


def _verification_report(criteria, overall):
    return {
        "component_id": COMPONENT_ID,
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _default_v():
    return _verification_report([], "pass")


def _license():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "ls@1",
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


def _secret():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _generation_result(files, model_call_error=None, refused=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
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


def _attempt(outcome, error_category, surface_ok, overall):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _fail_criterion(cid, origin):
    return {
        "id": cid,
        "covers": cid.replace("AC-", "R-"),
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": "assertion failed", "expected": 1, "actual": 2},
        "failure_origin": origin,
    }


def _pass_criterion(cid):
    return {
        "id": cid,
        "covers": cid.replace("AC-", "R-"),
        "kind": "generated-test",
        "result": "pass",
    }


def _loop_result_for(outcome):
    files = {"foo.py": "x = 1\n"}
    impl_report = _verification_report(
        [_fail_criterion("AC-FOO-001", "implementation")], "fail"
    )
    if outcome == "generation_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, "network", None, None)],
            "generation_result": _generation_result(
                {}, model_call_error={"category": "network", "message": "boom"}
            ),
            "verification_report": None,
            "surface_report": None,
        }
    if outcome == "surface_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, None, False, None)],
            "generation_result": _generation_result(files),
            "verification_report": None,
            "surface_report": {
                "ok": False,
                "findings": [{"kind": "import_error", "message": "cannot import foo"}],
            },
        }
    if outcome == "verification_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, None, True, "fail")],
            "generation_result": _generation_result(files),
            "verification_report": impl_report,
            "surface_report": {"ok": True, "findings": []},
        }
    if outcome == "refused":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt(outcome, None, None, None)],
            "generation_result": _generation_result({}, refused="refused by policy"),
            "verification_report": None,
            "surface_report": None,
        }
    raise AssertionError("unknown outcome " + outcome)


def _log_header(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


def _write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)


def _build_repo(repo_root, log_path, loop_result):
    gen = repo_root / "gen"
    header = _log_header(log_path)

    key_src = (
        "class Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
    )
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        header
        + key_src
        + "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        header
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': '', 'fixtures': {}}\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers')\n"
        "    return {}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        header
        + "LOOP_RESULT = " + repr(loop_result) + "\n"
        "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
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
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "V = " + repr(_default_v()) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify')\n"
        "    return dict(V)\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        header
        + "L = " + repr(_license()) + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return dict(L)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        header
        + "S = " + repr(_secret()) + "\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return dict(S)\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    r = dict(S)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        header
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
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
        header
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n",
    )


def _run(tmp_path, loop_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    _build_repo(repo_root, log_path, loop_result)
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")
    calls = [line for line in log_path.read_text().splitlines() if line]
    return result, calls


@pytest.mark.parametrize(
    "outcome,reason",
    [
        ("generation_failed", "model_call_error"),
        ("surface_failed", "surface_check_failed"),
        ("verification_failed", "verification_failed"),
        ("refused", "refused"),
    ],
)
def test_block_reason_follows_last_attempt_outcome(tmp_path, outcome, reason):
    result, calls = _run(tmp_path, _loop_result_for(outcome))
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_verification_failed_with_only_test_origin_failures_is_test_authoring_failed(tmp_path):
    report = _verification_report(
        [_fail_criterion("AC-FOO-001", "test"), _pass_criterion("AC-FOO-002")],
        "fail",
    )
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt("verification_failed", None, True, "fail")],
        "generation_result": _generation_result({"foo.py": "x = 1\n"}),
        "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }
    result, calls = _run(tmp_path, loop_result)
    assert "run_attempts" in calls
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"