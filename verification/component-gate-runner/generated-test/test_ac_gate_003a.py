# hotdocs-criterion: sha256:236dd1a02107bf5180176d0c69c51533359136f9253648a238d1d390de2a6e41
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HASH = "sha256:" + "0" * 64

ATTEMPTS = [
    {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
     "error_category": None, "surface_ok": True, "overall": "fail",
     "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
     "reauthored_tests": []},
    {"number": 2, "outcome": "passed", "retry_feedback": ["R-FOO-001"],
     "error_category": None, "surface_ok": True, "overall": "pass",
     "failed_requirements": [], "transcript_sha256": None,
     "reauthored_tests": []},
]

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": HASH,
    "model": "m1",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "def run():\n    return 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": ["foo.py:1: a -> b"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

SURFACE_REPORT = {"ok": True, "findings": []}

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


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(dict(call=name)) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log_path):
    h = _header(log_path)

    _write(repo_root, "provenance-checker", h + (
        "HASH = 'sha256:' + '0' * 64\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = HASH\n"
        "        self.spec_bundle_parts = dict(spec=HASH, dependency_code=HASH)\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v1",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return " + repr({
            "hit": False,
            "reason": "no manifest",
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
        }) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return " + repr({
            "hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None,
        }) + "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return " + repr({
            "targets": [], "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [],
            "degraded": False,
        }) + "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return " + repr({
            "component_id": "comp-foo",
            "spec_bundle_hash": HASH,
            "spec": "spec",
            "interface": "interface",
            "constraints": "",
            "dependency_interfaces": {},
            "dependency_context": {},
            "dependency_usage": {},
            "vars": {},
            "glossary": "",
            "hint_code": None,
            "spec_bundle_parts": {"spec": HASH, "dependency_code": HASH},
        }) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return dict(component_id=component_id, criterion_id=criterion_id, covers='',\n"
        "                criterion_text='', requirement_text='', interface='', glossary='',\n"
        "                dependency_interfaces=dict(), testing='')\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return " + repr({
            "passed": True,
            "stop_reason": "passed",
            "attempts": ATTEMPTS,
            "generation_result": GENERATION_RESULT,
            "verification_report": VERIFICATION_REPORT,
            "surface_report": SURFACE_REPORT,
        }) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return dict(model_call_error=None, file=None)\n"
        "    def judge(bundle):\n"
        "        return dict(result='pass', rationale=None)\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return dict(attempt_id='2026-01-01T00:00:00Z-a', component_id=component_id,\n"
        "                timestamp='2026-01-01T00:00:00Z', spec_bundle_hash=spec_bundle_hash,\n"
        "                generation=dict(), verification=None)\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return dict(scope='whole-corpus', ready=True, components=dict(), capabilities=dict(),\n"
        "                secret_scan=None, not_ready_reasons=[])\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return " + repr(dict(SECRET_SCAN, scope="precommit")) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return dict(allowlist=dict(version=1, entries=[]), ineligible=[])\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return dict()\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003a_loop_attempts_passed_through_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _calls(log_path)
    assert calls.count("run_attempts") == 1, calls

    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    attempts = field(result, "attempts")
    assert list(attempts) == ATTEMPTS
    assert len(attempts) == 2
    assert attempts[0]["number"] == 1
    assert attempts[0]["outcome"] == "verification_failed"
    assert attempts[1]["number"] == 2
    assert attempts[1]["outcome"] == "passed"
    verification = field(result, "verification")
    assert field(verification, "overall") == "pass"