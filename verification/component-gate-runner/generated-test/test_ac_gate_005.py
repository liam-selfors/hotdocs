# hotdocs-criterion: sha256:bda262c90a406a8ab25bf97e84cf3f81e9f87656c62c27f937593f4c059c4ead
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

ASSETS = [
    {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "d" * 64,
        "versions": {"python": "3.12.4"},
        "lockfile_sha256": None,
    }
]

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
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0-fake-marker",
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
    "interface_drift_findings": [],
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": ASSETS,
    "drivers": [],
    "overall": "pass",
}

STORED_LICENSE = dict(LICENSE_RESULT, gate_version="license_scanner@4.0.0-stored")
STORED_SECRET = dict(SECRET_RESULT, gate_version="secret_scanner@stored")

MISS_RESULT = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

HIT_RESULT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": STORED_LICENSE,
    "secret_scan": STORED_SECRET,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m1",
    "prompt_version": "v12",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "cut off"},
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
            "error_category": "truncated_response",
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


def _common(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, named):\n"
        "    entry = {'fn': fn, 'args': {k: str(v) for k, v in named.items()}}\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log_path, check_result):
    common = _common(log_path)

    _write(
        repo_root,
        "provenance-checker",
        common
        + "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return types.SimpleNamespace(spec_bundle_hash=" + repr(SPEC_HASH)
        + ", spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS)
        + ", gate_versions=" + repr(GATE_VERSIONS)
        + ", assets=" + repr(ASSETS)
        + ", drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return " + repr(check_result) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        repo_root,
        "spec-bundle-assembler",
        common
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler.assemble', {'component_id': component_id, 'repo_root': repo_root, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec_bundle_assembler.assemble_criterion', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    _write(
        repo_root,
        "generation-loop",
        common
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('generation_loop.run_attempts', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation_loop.make_closures', {'model': model, 'repo_root': repo_root})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        repo_root,
        "provenance-tracker",
        common
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker.write_attempt_record', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('provenance_tracker.check_readiness', {'repo_root': repo_root})\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('provenance_tracker.last_requirement_failures', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return []\n",
    )

    _write(
        repo_root,
        "verifier-orchestrator",
        common
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier_orchestrator.verify', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
    )

    _write(
        repo_root,
        "license-scanner",
        common
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_scanner.gate_version', {'repo_root': repo_root})\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
    )

    _write(
        repo_root,
        "secret-scanner",
        common
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan', {'repo_root': repo_root})\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files', {'repo_root': repo_root})\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_scanner.gate_version', {'repo_root': repo_root})\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    _log('secret_scanner.propose', {'repo_root': repo_root})\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        repo_root,
        "provenance-writer",
        common
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('provenance_writer.code_files', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {}\n",
    )

    _write(
        repo_root,
        "spec-reviewer",
        common
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec_reviewer.open_contradictions', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('spec_reviewer.check', {'repo_root': repo_root})\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_miss_with_generation_failed_runs_both_scans(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path, MISS_RESULT)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "generation_loop.run_attempts" in names

    license_calls = [c for c in calls if c["fn"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["fn"] == "secret_scanner.scan"]
    assert len(license_calls) == 1, names
    assert len(secret_calls) == 1, names
    assert license_calls[0]["args"]["component_id"] == "comp-foo"
    assert license_calls[0]["args"]["repo_root"] == str(repo_root)
    assert secret_calls[0]["args"]["repo_root"] == str(repo_root)

    assert names.index("license_scanner.scan") < names.index("secret_scanner.scan")
    assert names.index("generation_loop.run_attempts") < names.index("license_scanner.scan")

    assert field(result, "license_scan") == LICENSE_RESULT
    assert field(result, "secret_scan") == SECRET_RESULT
    assert field(result, "provenance_hit") is False


def test_short_circuiting_hit_calls_no_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path, HIT_RESULT)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "provenance_checker.check_provenance" in names
    assert "license_scanner.scan" not in names
    assert "secret_scanner.scan" not in names
    assert field(result, "provenance_hit") is True