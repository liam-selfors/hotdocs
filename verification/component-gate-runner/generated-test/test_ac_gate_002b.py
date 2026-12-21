# hotdocs-criterion: sha256:652c9f6ec15bd2eb59e6d00784531d1664ff47addf64f04c12f4e7d391ab90a7
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _verification_report_literal():
    return (
        "{\n"
        "    'component_id': 'comp-foo',\n"
        "    'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
        "    'requirement_results': {'R-FOO-001': 'pass'},\n"
        "    'interface_drift': False,\n"
        "    'mutation_score': None,\n"
        "    'mutation_error': None,\n"
        "    'mutation_threshold': None,\n"
        "    'mutation_mutants': None,\n"
        "    'mutation_killed': None,\n"
        "    'mutation_survivors': [],\n"
        "    'assets': [],\n"
        "    'drivers': [],\n"
        "    'overall': 'pass',\n"
        "}"
    )


def _license_result_literal():
    return (
        "{\n"
        "    'component_id': component_id,\n"
        "    'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "    'evaluated': False,\n"
        "    'reason': 'no-reference-corpus',\n"
        "    'similarity_score': None,\n"
        "    'block_threshold': None,\n"
        "    'blocked': False,\n"
        "    'matches': [],\n"
        "    'notified': False,\n"
        "    'notification_delivery_error': None,\n"
        "    'cache_hit': False,\n"
        "}"
    )


def _secret_result_literal(scope):
    return (
        "{\n"
        "    'scope': " + repr(scope) + ",\n"
        "    'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "    'flagged': False,\n"
        "    'matches': [],\n"
        "    'allowed': [],\n"
        "    'digests': [],\n"
        "    'unused_allowlist_entries': [],\n"
        "    'notified': False,\n"
        "    'notification_delivery_error': None,\n"
        "    'cache_hit': False,\n"
        "}"
    )


def _build_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    prelude = _log_prelude(log_path)

    provenance_checker = (
        prelude
        + "class SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'legacy/foo/'\n"
        "        self.source_hash = 'sha256:' + '0' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@5.0.0'\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return SealedKey()\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    _write(gen / "provenance-checker" / "provenance_checker.py", provenance_checker)

    generation_loop = (
        prelude
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def _sentinel_test_author(bundle):\n"
        "    _log({'call': 'sentinel_test_author'})\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_sentinel_test_author.sentinel_tag = 'SENTINEL-TEST-AUTHOR'\n"
        "\n"
        "def _sentinel_judge(bundle):\n"
        "    _log({'call': 'sentinel_judge'})\n"
        "    return {'result': 'pass', 'rationale': None}\n"
        "_sentinel_judge.sentinel_tag = 'SENTINEL-JUDGE'\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model, 'seed': seed,\n"
        "          'seed_type': type(seed).__name__,\n"
        "          'repo_root': repr(repo_root), 'repo_root_type': type(repo_root).__name__,\n"
        "          'llm_backend': repr(llm_backend),\n"
        "          'test_author_id': id(_sentinel_test_author), 'judge_id': id(_sentinel_judge)})\n"
        "    return (_sentinel_test_author, _sentinel_judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
    )
    _write(gen / "generation-loop" / "generation_loop.py", generation_loop)

    verifier = (
        prelude
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'judge_tag': getattr(judge, 'sentinel_tag', None),\n"
        "          'test_author_tag': getattr(test_author, 'sentinel_tag', None),\n"
        "          'judge_id': id(judge), 'test_author_id': id(test_author)})\n"
        "    return " + _verification_report_literal() + "\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verifier)

    license_scanner = (
        prelude
        + "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return " + _license_result_literal() + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write(gen / "license-scanner" / "license_scanner.py", license_scanner)

    secret_scanner = (
        prelude
        + "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return " + _secret_result_literal("full") + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log({'call': 'secret_scan_files'})\n"
        "    return " + _secret_result_literal("precommit") + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(gen / "secret-scanner" / "secret_scanner.py", secret_scanner)

    provenance_writer = (
        prelude
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        "    return None\n"
    )
    _write(gen / "provenance-writer" / "provenance_writer.py", provenance_writer)

    assembler = (
        prelude
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler)

    tracker = (
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
    )
    _write(gen / "provenance-tracker" / "provenance_tracker.py", tracker)

    reviewer = (
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
    )
    _write(gen / "spec-reviewer" / "spec_reviewer.py", reviewer)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_from_make_closures_passed_to_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)
    assert result is not None

    entries = _read_log(log_path)

    make_calls = [e for e in entries if e["call"] == "make_closures"]
    assert len(make_calls) == 1, entries
    mc = make_calls[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["seed_type"] == "int"
    assert mc["repo_root"] == repr(repo_root)
    assert mc["repo_root_type"] == type(repo_root).__name__
    assert mc["llm_backend"] == repr(None)

    verify_calls = [e for e in entries if e["call"] == "verify"]
    assert len(verify_calls) == 1, entries
    vc = verify_calls[0]
    assert vc["component_id"] == "comp-foo"
    assert vc["test_author_tag"] == "SENTINEL-TEST-AUTHOR"
    assert vc["judge_tag"] == "SENTINEL-JUDGE"
    assert vc["test_author_id"] == mc["test_author_id"]
    assert vc["judge_id"] == mc["judge_id"]

    # make_closures precedes verify, and the sealed path never runs the generation loop
    names = [e["call"] for e in entries]
    assert names.index("make_closures") < names.index("verify")
    assert "run_attempts" not in names