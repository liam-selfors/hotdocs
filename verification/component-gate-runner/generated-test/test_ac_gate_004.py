# hotdocs-criterion: sha256:c1a50e97bfbe9aa7e656ba98061cdc11dab367fdfebf221411e70f690cc0ee5e
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    entry = {'call': name, 'args': [repr(a) for a in args],\n"
        "             'kwargs': sorted(kwargs.keys())}\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _license_result():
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


def _secret_result():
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


def _verification_report(criteria):
    req = {}
    for c in criteria:
        req[c["covers"]] = c["result"]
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


def _generation_result(files=None, model_call_error=None, refused=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "m-test",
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


def _attempt(outcome, surface_ok, overall, error_category, failed):
    return {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed,
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _impl_fail_criterion():
    return {
        "id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
        "failure_origin": "implementation",
    }


def _loop_result(outcome):
    files = {"foo.py": "X = 1\n"}
    if outcome == "generation_failed":
        return {
            "passed": False,
            "stop_reason": "not_retried",
            "attempts": [_attempt("generation_failed", None, None, "network", [])],
            "generation_result": _generation_result(
                model_call_error={"category": "network", "message": "boom"}
            ),
            "verification_report": None,
            "surface_report": None,
        }
    if outcome == "surface_failed":
        return {
            "passed": False,
            "stop_reason": "max_attempts",
            "attempts": [_attempt("surface_failed", False, None, None, [])],
            "generation_result": _generation_result(files=files),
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
            "attempts": [_attempt("verification_failed", True, "fail", None, ["R-FOO-001"])],
            "generation_result": _generation_result(files=files),
            "verification_report": _verification_report([_impl_fail_criterion()]),
            "surface_report": {"ok": True, "findings": []},
        }
    if outcome == "refused":
        return {
            "passed": False,
            "stop_reason": "refused",
            "attempts": [_attempt("refused", None, None, None, [])],
            "generation_result": _generation_result(refused="spec not ready"),
            "verification_report": None,
            "surface_report": None,
        }
    raise AssertionError(outcome)


def _build_repo(repo_root, log_path, loop_result):
    h = _header(log_path)

    # component's own spec (criteria read for R-GATE-015)
    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "requirements").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n"
    )
    for n in ("001", "002"):
        (comp / "requirements" / ("R-FOO-" + n + ".md")).write_text(
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** — Foo MUST work.\n"
        )
        (comp / "acceptance" / ("AC-FOO-" + n + ".md")).write_text(
            "# AC-FOO-" + n + "\n\nCovers: R-FOO-" + n + "\nKind: generated-test\n"
        )

    _write(repo_root, "provenance-checker", h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "a" * 64) + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr("sha256:" + "a" * 64) + ",\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {}\n"
    ))

    _write(repo_root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "RESULT = " + repr(loop_result) + "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, model)\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model, seed)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id)\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(_verification_report([_impl_fail_criterion()])) + "\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(_license_result()) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(_secret_result()) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = " + repr(_secret_result()) + "\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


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
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, _loop_result(outcome))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == reason


def test_test_origin_failures_give_test_authoring_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    criteria = [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "no sound test", "expected": None, "actual": None},
            "failure_origin": "test",
        },
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "generated-test",
            "result": "pass",
        },
    ]
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt("verification_failed", True, "fail", None, ["R-FOO-001"])],
        "generation_result": _generation_result(files={"foo.py": "X = 1\n"}),
        "verification_report": _verification_report(criteria),
        "surface_report": {"ok": True, "findings": []},
    }
    _build_repo(repo_root, log_path, loop_result)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    assert "run_attempts" in _calls(log_path)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "test_authoring_failed"