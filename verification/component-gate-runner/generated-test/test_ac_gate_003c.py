# hotdocs-criterion: sha256:07144756ad1cf5c10efa99ae3d0b2287e32ab1a597edca9b4b38501651226500
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, args):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': [repr(a) for a in args]}) + '\\n')\n"
        "\n"
    )


_V_SRC = (
    "def _v(component_id):\n"
    "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
    "            'overall': 'pass'}\n"
    "\n"
)


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log_path):
    pre = _prelude(log_path)

    _write(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id, repo_root])\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id, repo_root])\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id, spec_bundle_hash])\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id, repo_root])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id, repo_root, mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id])\n"
        "    raise PreconditionFailure('not used')\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', [component_id, repo_root])\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id, repo_root])\n"
        "    return []\n"
    ))

    _write(repo_root, "generation-loop", pre + _V_SRC + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', [component_id, model])\n"
        "    generation_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
        "        'prompt_version': 'v1', 'cache_hit': False, 'files': {},\n"
        "        'model_call_error': {'category': 'timeout', 'message': 't'},\n"
        "        'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
        "        'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "    attempt = {'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
        "               'error_category': 'timeout', 'surface_ok': None, 'overall': None,\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': [attempt],\n"
        "            'generation_result': generation_result, 'verification_report': None,\n"
        "            'surface_report': None}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model, seed])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id])\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + _V_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', [component_id, mutate])\n"
        "    return _v(component_id)\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', [component_id, repo_root])\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "def _s():\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', [repo_root])\n"
        "    return _s()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files', [paths])\n"
        "    return _s()\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', [component_id])\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', [component_id])\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003c_model_call_error_blocks_with_no_verification(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    _build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert "run_attempts" in calls

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    assert field(result, "model_call_error") == {"category": "timeout", "message": "t"}
    assert field(result, "verification") is None