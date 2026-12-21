# hotdocs-criterion: sha256:ebb87dbee7cec64474169eb1a728c0fc5099ab28f23e25e075703bc643b36328
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPERS = (
    "import json\n"
    "import pathlib\n"
    "\n"
    "def _plain(v):\n"
    "    if isinstance(v, pathlib.PurePath):\n"
    "        return str(v)\n"
    "    try:\n"
    "        json.dumps(v)\n"
    "        return v\n"
    "    except Exception:\n"
    "        return repr(v)\n"
    "\n"
    "def _log(fn, *args, **kwargs):\n"
    "    entry = {'fn': fn, 'args': [_plain(a) for a in args],\n"
    "             'kwargs': {k: _plain(v) for k, v in kwargs.items()}}\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
)


G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "G1 cut off"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

G2 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 2\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

R2 = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": ["foo.py:1: R2 marker"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

ATTEMPT1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "truncated_response", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}
ATTEMPT2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build(repo_root, log, tracker_raises):
    head = "LOG = " + repr(str(log)) + "\n" + LOG_HELPERS

    _write(repo_root, "provenance-checker", "provenance_checker", head + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1',\n"
        "            'verifier': 'v@1', 'license_scanner': 'l@1',\n"
        "            'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id, repo_root)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id, repo_root)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id, spec_bundle_hash)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", head + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", head + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k',\n"
        "            'spec': 's', 'interface': 'i', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise AssertionError('not expected')\n"
    ))

    _write(repo_root, "generation-loop", "generation_loop", head + (
        "G1 = " + repr(G1) + "\n"
        "G2 = " + repr(G2) + "\n"
        "R2 = " + repr(R2) + "\n"
        "A1 = " + repr(ATTEMPT1) + "\n"
        "A2 = " + repr(ATTEMPT2) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
        "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', component_id)\n"
        "    on_attempt(A1, G1, None)\n"
        "    on_attempt(A2, G2, R2)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [A1, A2],\n"
        "            'generation_result': G2, 'verification_report': R2,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    return (lambda b: None, lambda b: None)\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", head + (
        "RAISES = " + repr(bool(tracker_raises)) + "\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id, generation_result,\n"
        "         verification_report, spec_bundle_hash, repo_root)\n"
        "    if RAISES:\n"
        "        raise RuntimeError('attempt record write failed')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-abc123', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': _plain(generation_result),\n"
        "            'verification': _plain(verification_report)}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    raise AssertionError('not expected')\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", head + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    raise AssertionError('verify not expected on this path')\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", head + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'l@1', 'evaluated': True,\n"
        "            'reason': None, 'similarity_score': 0.0, 'block_threshold': 0.7,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'l@1'\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", head + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'full', 'gate_version': 's@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 's@1'\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", head + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
    ))


def _read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_write_attempt_record_called_once_per_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build(repo_root, log, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = [e for e in _read_log(log) if e["fn"] == "write_attempt_record"]
    assert len(calls) == 2, calls

    first, second = calls
    assert first["args"][0] == "comp-foo"
    assert first["args"][1] == G1
    assert first["args"][2] is None
    assert first["args"][3] == "sha256:k"
    assert first["args"][4] == str(repo_root)

    assert second["args"][0] == "comp-foo"
    assert second["args"][1] == G2
    assert second["args"][2] == R2
    assert second["args"][3] == "sha256:k"
    assert second["args"][4] == str(repo_root)


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build(repo_root, log, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = [e for e in _read_log(log) if e["fn"] == "write_attempt_record"]
    assert len(calls) >= 1, "the raising write_attempt_record was never called"
    assert field(result, "blocked") is False