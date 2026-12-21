# hotdocs-criterion: sha256:2c38ab79efc9f9fbee975418c6aa340ddcb1b93635702c16a11a9ff12791ae33
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"

LICENSE_RESULT = {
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

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

HIT_LICENSE = dict(LICENSE_RESULT, gate_version="license_scanner@4.0.0-stored-hit")
HIT_SECRET = dict(SECRET_RESULT, gate_version="secret_scanner@stored-hit")

MISS_CHECK = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

HIT_CHECK = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": HIT_LICENSE,
    "secret_scan": HIT_SECRET,
    "environment_changes": [],
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:aa",
    "model": "m1",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "network", "message": "boom"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": False,
    "stop_reason": "not_retried",
    "attempts": [
        {
            "number": 1,
            "outcome": "generation_failed",
            "retry_feedback": [],
            "error_category": "network",
            "surface_ok": None,
            "overall": None,
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": None,
    "surface_report": None,
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'kwargs': dict((k, str(v)) for k, v in kwargs.items())}) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log_path, check_result):
    pre = _prelude(log_path)

    _write(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:aa'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:bb', 'dependency_code': 'sha256:cc'}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0', 'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus', 'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "CHECK = " + repr(check_result) + "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return CHECK\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None, 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec_reviewer.open_contradictions', component_id=component_id, repo_root=repo_root)\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('spec_reviewer.check', repo_root=repo_root)\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler.assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:aa', 'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:bb', 'dependency_code': 'sha256:cc'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec_bundle_assembler.assemble_criterion', component_id=component_id, repo_root=repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", pre + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "LOOP = " + repr(LOOP_RESULT) + "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('generation_loop.run_attempts', component_id=component_id, repo_root=repo_root)\n"
        "    return LOOP\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation_loop.make_closures', repo_root=repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker.write_attempt_record', component_id=component_id, repo_root=repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier_orchestrator.verify', component_id=component_id, repo_root=repo_root)\n"
        "    return REPORT\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "RESULT = " + repr(LICENSE_RESULT) + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan', component_id=component_id, repo_root=repo_root)\n"
        "    return RESULT\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "RESULT = " + repr(SECRET_RESULT) + "\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan', repo_root=repo_root)\n"
        "    return RESULT\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files', repo_root=repo_root)\n"
        "    return dict(RESULT, scope='precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_scanners_run_on_miss_with_generation_failed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path, MISS_CHECK)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    calls = _read_log(log_path)
    license_calls = [c for c in calls if c["call"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["call"] == "secret_scanner.scan"]

    assert len(license_calls) == 1, calls
    assert license_calls[0]["kwargs"]["component_id"] == "comp-foo"
    assert license_calls[0]["kwargs"]["repo_root"] == str(repo_root)

    assert len(secret_calls) == 1, calls
    assert secret_calls[0]["kwargs"]["repo_root"] == str(repo_root)

    assert field(result, "license_scan") == LICENSE_RESULT
    assert field(result, "secret_scan") == SECRET_RESULT


def test_scanners_not_called_on_short_circuiting_hit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path, HIT_CHECK)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    calls = _read_log(log_path)
    names = [c["call"] for c in calls]
    assert "provenance_checker.check_provenance" in names, names
    assert "license_scanner.scan" not in names, names
    assert "secret_scanner.scan" not in names, names
    assert field(result, "provenance_hit") is True