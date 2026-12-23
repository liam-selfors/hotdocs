# hotdocs-criterion: sha256:4e0627e0e35812de7c3150c55bb2864a8d6668f87ef9c48dfe335d203866b338
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _common(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


HASH = "sha256:" + "a" * 64

PROVENANCE_CHECKER = (
    "HASH = " + repr(HASH) + "\n"
    "class ProvenanceKey:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = HASH\n"
    "        self.spec_bundle_parts = {'spec': HASH, 'dependency_code': HASH}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': HASH, 'versions': {'python': '3.14.6'},\n"
    "                        'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key'})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key'})\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance'})\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'fn': 'check_sealed_provenance'})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "HASH = " + repr(HASH) + "\n"
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'fn': 'assemble', 'mode': mode})\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': HASH, 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
    "            'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': HASH, 'dependency_code': HASH}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'fn': 'assemble_criterion'})\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '',\n"
    "            'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
)

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
         "result": "fail", "failure_origin": "implementation",
         "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2}},
    ],
    "requirement_results": {"R-FOO-001": "fail"},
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

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": HASH,
    "model": "m1",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": ["R-FOO-001"],
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}


def _attempt(number, feedback):
    return {"number": number, "outcome": "verification_failed", "retry_feedback": feedback,
            "error_category": None, "surface_ok": True, "overall": "fail",
            "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
            "reauthored_tests": []}


ATTEMPTS = [_attempt(1, []), _attempt(2, ["R-FOO-001"]), _attempt(3, ["R-FOO-001"])]

GENERATION_LOOP = (
    "ATTEMPTS = " + repr(ATTEMPTS) + "\n"
    "GENERATION_RESULT = " + repr(GENERATION_RESULT) + "\n"
    "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log({'fn': 'run_attempts', 'retry_feedback': retry_feedback,\n"
    "          'retry_feedback_is_none': retry_feedback is None,\n"
    "          'max_attempts': max_attempts, 'mode': mode})\n"
    "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': ATTEMPTS,\n"
    "            'generation_result': GENERATION_RESULT,\n"
    "            'verification_report': VERIFICATION_REPORT,\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record'})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
)

VERIFIER_ORCHESTRATOR = (
    "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'fn': 'verify'})\n"
    "    return VERIFICATION_REPORT\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan'})\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_RESULT = (
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
    "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
    "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    + SECRET_RESULT +
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    + SECRET_RESULT +
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_provenance'})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions'})\n"
    "    return []\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write_fake(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_common(log_path) + body)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003b_run_attempts_called_once_and_blocked(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path)
    _write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path)
    _write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    _write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    _write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m1")

    calls = _read_log(log_path)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(run_calls) == 1, calls
    assert run_calls[0]["retry_feedback_is_none"] is True
    assert run_calls[0]["retry_feedback"] is None
    assert run_calls[0]["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"
    assert list(field(result, "attempts")) == ATTEMPTS