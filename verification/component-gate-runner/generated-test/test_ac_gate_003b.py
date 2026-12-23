# hotdocs-criterion: sha256:d4dafb51b24ebc476e0e5b77543e9a215e78f3182f17e3cb7e8f068c977e4c84
import json
from pathlib import Path

import component_gate_runner


SLUG = "foo"
COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    entry = {'call': name}\n"
        "    entry.update(kw)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


VERIFICATION_REPORT_SRC = (
    "def _report(overall):\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test',\n"
    "                      'result': 'fail', 'failure_origin': 'implementation',\n"
    "                      'failure_detail': {'message': 'boom', 'expected': 1, 'actual': 2}}],\n"
    "        'requirement_results': {'R-FOO-001': 'fail'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': None,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': None,\n"
    "        'mutation_mutants': None,\n"
    "        'mutation_killed': None,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': overall,\n"
    "    }\n"
    "\n"
)


def _install_fakes(repo_root, log_path):
    pre = _prelude(log_path)

    _write(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                              'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                              'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id)\n"
        "    return {}\n"
    ))

    _write(repo_root, "generation-loop", pre + VERIFICATION_REPORT_SRC + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def _attempt(n, feedback):\n"
        "    return {'number': n, 'outcome': 'verification_failed', 'retry_feedback': feedback,\n"
        "            'error_category': None, 'surface_ok': True, 'overall': 'fail',\n"
        "            'failed_requirements': ['R-FOO-001'], 'transcript_sha256': None,\n"
        "            'reauthored_tests': []}\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, model=model, mode=mode,\n"
        "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,\n"
        "         allow_unisolated_exec=allow_unisolated_exec)\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "           'model': model, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "           'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
        "           'retry_feedback': ['R-FOO-001'], 'mode': 'single', 'transcript_sha256': None,\n"
        "           'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts',\n"
        "            'attempts': [_attempt(1, []), _attempt(2, ['R-FOO-001']), _attempt(3, ['R-FOO-001'])],\n"
        "            'generation_result': gen, 'verification_report': _report('fail'),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model)\n"
        "    return (lambda bundle: None, lambda bundle: None)\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + VERIFICATION_REPORT_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return _report('fail')\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', component_id=component_id)\n"
        "    return {}\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003b(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _install_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m1")

    calls = _read_log(log_path)
    loop_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert len(loop_calls) == 1, calls
    assert loop_calls[0]["retry_feedback"] is None
    assert loop_calls[0]["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    attempts = field(result, "attempts")
    assert [a["number"] for a in attempts] == [1, 2, 3]
    assert attempts[-1]["outcome"] == "verification_failed"