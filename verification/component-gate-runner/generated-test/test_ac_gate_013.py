# hotdocs-criterion: sha256:f450d7e90aef94c47aaac1211b186938d5c43feb40471bd7c87837b7d6c9c5b7
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': kw}, default=repr) + '\\n')\n"
)

VERIFICATION_REPORT = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)


def provenance_checker_src(reason):
    return (
        "REASON = " + repr(reason) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@2'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash, gate_versions=gate_versions)\n"
        "    return {'hit': False, 'reason': REASON, 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP_SRC = (
    VERIFICATION_REPORT
    + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'model': model,\n"
    "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "           'model_call_error': None, 'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "           'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': gen, 'verification_report': _report(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
)

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)

VERIFIER_SRC = (
    VERIFICATION_REPORT
    + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, judge_callable=callable(judge),\n"
    "         test_author_callable=callable(test_author))\n"
    "    return _report(component_id)\n"
)

LICENSE_SRC = (
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

SECRET_SRC = (
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return scan(repo_root)\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
)

WRITER_SRC = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)


def build_repo(repo_root, log_path, reason):
    header = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER
    fakes = {
        ("provenance-checker", "provenance_checker"): provenance_checker_src(reason),
        ("spec-bundle-assembler", "spec_bundle_assembler"): ASSEMBLER_SRC,
        ("generation-loop", "generation_loop"): GENERATION_LOOP_SRC,
        ("provenance-tracker", "provenance_tracker"): TRACKER_SRC,
        ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_SRC,
        ("license-scanner", "license_scanner"): LICENSE_SRC,
        ("secret-scanner", "secret_scanner"): SECRET_SRC,
        ("provenance-writer", "provenance_writer"): WRITER_SRC,
        ("spec-reviewer", "spec_reviewer"): REVIEWER_SRC,
    }
    for (slug, module), body in fakes.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body)

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
    }
    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True, exist_ok=True)
    (foo / ".provenance.json").write_text(json.dumps(manifest))


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def calls_named(calls, name):
    return [c for c in calls if c["fn"] == name]


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_listed_reason_reverifies_committed_code(tmp_path, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert len(calls_named(calls, "verify")) == 1
    assert calls_named(calls, "run_attempts") == []
    assert calls_named(calls, "assemble") == []

    writes = calls_named(calls, "write_provenance")
    assert len(writes) == 1
    inputs = writes[0]["args"]["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@2"}
    generation_result = inputs["generation_result"]
    assert field(generation_result, "spec_bundle_hash") == "sha256:k"

    assert field(result, "reverified") is True


def test_gate_versions_differ_regenerates(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert calls_named(calls, "verify") == []
    assert len(calls_named(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False