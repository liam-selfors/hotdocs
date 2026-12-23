# hotdocs-criterion: sha256:5b09107c2794658c39eaad2624188a3cf21892e1e4205612908c7efa397d079e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _report_source():
    return (
        "def _report(component_id):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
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
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
    )


def _build_fakes(repo_root, log_path):
    h = _header(log_path)

    provenance_checker = h + (
        "class _SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'legacy/foo/'\n"
        "        self.source_hash = 'sha256:' + '0' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id, 'repo_root': str(repo_root)})\n"
        "    return _SealedKey()\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no_manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    _write(repo_root, "provenance-checker", provenance_checker)

    generation_loop = h + (
        "def _sentinel_test_author(bundle):\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_sentinel_test_author.sentinel_tag = 'SENTINEL_TEST_AUTHOR'\n"
        "\n"
        "def _sentinel_judge(bundle):\n"
        "    return {'result': 'pass', 'rationale': 'sentinel'}\n"
        "_sentinel_judge.sentinel_tag = 'SENTINEL_JUDGE'\n"
        "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model, 'seed': seed,\n"
        "          'repo_root': str(repo_root), 'repo_root_type': type(repo_root).__name__,\n"
        "          'llm_backend_is_none': llm_backend is None,\n"
        "          'test_author_id': id(_sentinel_test_author), 'judge_id': id(_sentinel_judge)})\n"
        "    return (_sentinel_test_author, _sentinel_judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts'})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
    )
    _write(repo_root, "generation-loop", generation_loop)

    verifier = h + _report_source() + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'judge_id': id(judge), 'test_author_id': id(test_author),\n"
        "          'judge_tag': getattr(judge, 'sentinel_tag', None),\n"
        "          'test_author_tag': getattr(test_author, 'sentinel_tag', None)})\n"
        "    return _report(component_id)\n"
    )
    _write(repo_root, "verifier-orchestrator", verifier)

    license_scanner = h + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write(repo_root, "license-scanner", license_scanner)

    secret_scanner = h + (
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    )
    _write(repo_root, "secret-scanner", secret_scanner)

    provenance_writer = h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )
    _write(repo_root, "provenance-writer", provenance_writer)

    assembler = h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion'})\n"
        "    return {}\n"
    )
    _write(repo_root, "spec-bundle-assembler", assembler)

    tracker = h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record'})\n"
        "    return {'attempt_id': 'x', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
        "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
    )
    _write(repo_root, "provenance-tracker", tracker)

    reviewer = h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
    )
    _write(repo_root, "spec-reviewer", reviewer)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_from_make_closures_passed_to_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)
    assert result is not None

    calls = _read_log(log_path)

    closures = [c for c in calls if c["call"] == "make_closures"]
    assert len(closures) == 1, calls
    mc = closures[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["repo_root"] == str(repo_root)

    verifies = [c for c in calls if c["call"] == "verify"]
    assert len(verifies) == 1, calls
    v = verifies[0]
    assert v["component_id"] == "comp-foo"
    assert v["test_author_tag"] == "SENTINEL_TEST_AUTHOR"
    assert v["judge_tag"] == "SENTINEL_JUDGE"
    assert v["test_author_id"] == mc["test_author_id"]
    assert v["judge_id"] == mc["judge_id"]

    names = [c["call"] for c in calls]
    assert names.index("make_closures") < names.index("verify")