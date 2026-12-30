# hotdocs-criterion: sha256:2ab91c5b99c9cc2221c6e3989c41b62fcd629e6d9e74246e1a245c7fa456ae61
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _rec(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + '\\n')\n"
        "\n"
    )


V_SRC = (
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)

L_SRC = (
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
)

S_SRC = (
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
)


def _provenance_checker_src(log_path, sealed_hit):
    return (
        _header(log_path)
        + V_SRC
        + L_SRC
        + S_SRC
        + "SEALED_HIT = " + repr(sealed_hit) + "\n"
        "\n"
        "class SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'pipeline/foo/'\n"
        "        self.source_hash = 'sha256:k'\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "\n"
        "class ProvenanceKey:\n"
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
        "    _rec('provenance_checker.current_sealed_key')\n"
        "    return SealedKey()\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _rec('provenance_checker.current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _rec('provenance_checker.check_provenance')\n"
        "    return {\n"
        "        'hit': True, 'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': _l(component_id),\n"
        "        'secret_scan': _s(),\n"
        "        'environment_changes': [], 'environment_error': None,\n"
        "        'code_changes': [], 'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _rec('provenance_checker.check_sealed_provenance')\n"
        "    if SEALED_HIT:\n"
        "        return {\n"
        "            'hit': True, 'sealed': True, 'reason': None,\n"
        "            'verification_report': {'overall': 'pass'},\n"
        "            'license_scan': None, 'secret_scan': None,\n"
        "            'owners': ['pipeline-team'], 'source_hash': 'sha256:k',\n"
        "            'written_at': '2026-11-02T00:00:00Z',\n"
        "        }\n"
        "    return {\n"
        "        'hit': False, 'sealed': True, 'reason': 'source_hash differs',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )


def _spec_bundle_assembler_src(log_path):
    return (
        _header(log_path)
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _rec('spec_bundle_assembler.assemble')\n"
        "    return {\n"
        "        'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "        'spec': '', 'interface': '', 'constraints': '',\n"
        "        'dependency_interfaces': {}, 'dependency_context': {},\n"
        "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "        'indirect_code': {}, 'testing_hash': 'sha256:e',\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _rec('spec_bundle_assembler.assemble_criterion')\n"
        "    return {\n"
        "        'component_id': component_id, 'criterion_id': criterion_id,\n"
        "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
        "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "        'testing': '', 'fixtures': {},\n"
        "    }\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _rec('spec_bundle_assembler.criterion_headers')\n"
        "    return {}\n"
    )


def _generation_loop_src(log_path):
    return (
        _header(log_path)
        + V_SRC
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _rec('generation_loop.make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _rec('generation_loop.run_attempts')\n"
        "    return {\n"
        "        'passed': True, 'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': {\n"
        "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
        "            'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
        "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
        "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "            'isolation': None,\n"
        "        },\n"
        "        'verification_report': _v(component_id),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
    )


def _provenance_tracker_src(log_path):
    return (
        _header(log_path)
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _rec('provenance_tracker.write_attempt_record')\n"
        "    return {\n"
        "        'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "        'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {}, 'verification': None,\n"
        "    }\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _rec('provenance_tracker.last_requirement_failures')\n"
        "    return []\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _rec('provenance_tracker.check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
        "            'capabilities': {}, 'secret_scan': None,\n"
        "            'not_ready_reasons': [], 'notes': []}\n"
    )


def _verifier_orchestrator_src(log_path):
    return (
        _header(log_path)
        + V_SRC
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _rec('verifier_orchestrator.verify')\n"
        "    return _v(component_id)\n"
    )


def _license_scanner_src(log_path):
    return (
        _header(log_path)
        + L_SRC
        + "def scan(component_id, repo_root):\n"
        "    _rec('license_scanner.scan')\n"
        "    return _l(component_id)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _rec('license_scanner.gate_version')\n"
        "    return 'ls@1'\n"
    )


def _secret_scanner_src(log_path):
    return (
        _header(log_path)
        + S_SRC
        + "def scan(repo_root):\n"
        "    _rec('secret_scanner.scan')\n"
        "    return _s()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _rec('secret_scanner.scan_files')\n"
        "    r = _s()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _rec('secret_scanner.gate_version')\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    _rec('secret_scanner.propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _provenance_writer_src(log_path):
    return (
        _header(log_path)
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _rec('provenance_writer.write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _rec('provenance_writer.write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _rec('provenance_writer.code_files')\n"
        "    return {}\n"
    )


def _spec_reviewer_src(log_path):
    return (
        _header(log_path)
        + "def open_contradictions(component_id, repo_root):\n"
        "    _rec('spec_reviewer.open_contradictions')\n"
        "    return []\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _make_repo(tmp_path, sealed_hit):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    _write(repo_root, "provenance-checker", _provenance_checker_src(log_path, sealed_hit))
    _write(repo_root, "spec-bundle-assembler", _spec_bundle_assembler_src(log_path))
    _write(repo_root, "generation-loop", _generation_loop_src(log_path))
    _write(repo_root, "provenance-tracker", _provenance_tracker_src(log_path))
    _write(repo_root, "verifier-orchestrator", _verifier_orchestrator_src(log_path))
    _write(repo_root, "license-scanner", _license_scanner_src(log_path))
    _write(repo_root, "secret-scanner", _secret_scanner_src(log_path))
    _write(repo_root, "provenance-writer", _provenance_writer_src(log_path))
    _write(repo_root, "spec-reviewer", _spec_reviewer_src(log_path))
    return repo_root, log_path


def _calls(log_path):
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_reverify_only_sealed_hit_short_circuits(tmp_path):
    repo_root, log_path = _make_repo(tmp_path, sealed_hit=True)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == {"overall": "pass"}

    calls = _calls(log_path)
    assert "verifier_orchestrator.verify" not in calls
    assert "generation_loop.make_closures" not in calls
    assert "license_scanner.scan" not in calls
    assert "secret_scanner.scan" not in calls
    assert "provenance_writer.write_sealed_provenance" not in calls


def test_reverify_only_sealed_miss_runs_sealed_gates(tmp_path):
    repo_root, log_path = _make_repo(tmp_path, sealed_hit=False)

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    calls = _calls(log_path)
    assert calls.count("verifier_orchestrator.verify") == 1
    assert calls.count("provenance_writer.write_sealed_provenance") == 1


def test_sealed_hit_without_reverify_only_runs_sealed_gates(tmp_path):
    repo_root, log_path = _make_repo(tmp_path, sealed_hit=True)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert calls.count("verifier_orchestrator.verify") == 1
    assert calls.count("provenance_writer.write_sealed_provenance") == 1