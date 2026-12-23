# hotdocs-criterion: sha256:d0eb31122387161c3e2d33df4e5ade5f1a93fe4718215a13ae5bc9c32a26f6bb
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = {'fn': fn}\n"
        "    rec.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
        "def _get(value, name):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
    )


REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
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


def _write(root, slug, source):
    module = slug.replace("-", "_")
    d = root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build(root, reason):
    log = root / "calls.log"
    pre = _prelude(log)

    _write(root, "provenance-checker", pre + (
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
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': " + repr(reason) + ",\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {}\n"
    ))

    _write(root, "generation-loop", pre + REPORT_SRC + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id)\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'model': model,\n"
        "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "           'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "           'isolation': None}\n"
        "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
        "            'generation_result': gen, 'verification_report': _report(component_id),\n"
        "            'surface_report': None}\n"
    ))

    _write(root, "verifier-orchestrator", pre + REPORT_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return _report(component_id)\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    _write(root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': True, 'reason': None, 'similarity_score': 0.1,\n"
        "            'block_threshold': 0.7, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(root, "secret-scanner", pre + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(root, "provenance-writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    gen = _get(inputs, 'generation_result')\n"
        "    _log('write_provenance', component_id=component_id,\n"
        "         gate_versions=_get(inputs, 'gate_versions'),\n"
        "         spec_bundle_hash=_get(gen, 'spec_bundle_hash'))\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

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
    (root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(manifest))
    return log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _named(calls, name):
    return [c for c in calls if c["fn"] == name]


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_listed_reason_is_reverified_without_generation(tmp_path, reason):
    root = tmp_path / "repo"
    root.mkdir()
    log = _build(root, reason)

    result = component_gate_runner.run_component_gates("comp-foo", root, "m")
    calls = _calls(log)

    assert len(_named(calls, "verify")) == 1
    assert _named(calls, "run_attempts") == []
    assert _named(calls, "assemble") == []
    writes = _named(calls, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["spec_bundle_hash"] == "sha256:k"
    assert writes[0]["gate_versions"] == {"verifier": "v@2"}
    assert field(result, "reverified") is True


def test_gate_versions_differ_is_not_reverified(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    log = _build(root, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", root, "m")
    calls = _calls(log)

    assert _named(calls, "verify") == []
    assert len(_named(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False