# hotdocs-criterion: sha256:b43c7c01977b065c8a9dd3eada90125074e8bc68d43b713442c1b3c469cd7d9c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HEADER = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
)


def _write_fake(repo_root, slug, source, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG = " + repr(str(log_path)) + "\n" + LOG_HEADER + source
    (d / (module_name + ".py")).write_text(text)


PROVENANCE_CHECKER_SRC = (
    "class SealedKey:\n"
    "    def __init__(self, owners, source_path, source_hash, verifier_version):\n"
    "        self.owners = owners\n"
    "        self.source_path = source_path\n"
    "        self.source_hash = source_hash\n"
    "        self.verifier_version = verifier_version\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
    "    return SealedKey(['pipeline-team'], 'legacy/foo/', 'sha256:' + '0' * 64,\n"
    "                     'verifier-orchestrator@5.0.0')\n"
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
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'call': 'current_provenance_key'})\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'call': 'check_provenance'})\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'call': 'check_sealed_provenance'})\n"
    "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

GENERATION_LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def _sentinel_test_author(bundle):\n"
    "    return {'model_call_error': None, 'file': None}\n"
    "_sentinel_test_author.sentinel_tag = 'SENTINEL-TEST-AUTHOR'\n"
    "\n"
    "def _sentinel_judge(bundle):\n"
    "    return {'result': 'pass', 'rationale': None}\n"
    "_sentinel_judge.sentinel_tag = 'SENTINEL-JUDGE'\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'call': 'make_closures', 'model': model, 'seed': seed,\n"
    "          'seed_type': type(seed).__name__,\n"
    "          'repo_root': str(repo_root), 'repo_root_is_path': isinstance(repo_root, __import__('pathlib').PurePath),\n"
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

VERIFIER_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'verify', 'component_id': component_id,\n"
    "          'judge_id': id(judge), 'test_author_id': id(test_author),\n"
    "          'judge_tag': getattr(judge, 'sentinel_tag', None),\n"
    "          'test_author_tag': getattr(test_author, 'sentinel_tag', None)})\n"
    "    return {'component_id': component_id,\n"
    "            'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-FOO-001': 'pass'},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
    "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
    "            'assets': [], 'drivers': [], 'overall': 'pass'}\n"
)

LICENSE_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log({'call': 'license_scan'})\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SRC = (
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

WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_provenance'})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

ASSEMBLER_SRC = (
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

TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'call': 'write_attempt_record'})\n"
    "    return {'attempt_id': 'x', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
    "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
)

REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'call': 'open_contradictions'})\n"
    "    return []\n"
)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_from_make_closures_passed_to_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER_SRC, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP_SRC, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path)
    _write_fake(repo_root, "license-scanner", LICENSE_SRC, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SRC, log_path)
    _write_fake(repo_root, "provenance-writer", WRITER_SRC, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", ASSEMBLER_SRC, log_path)
    _write_fake(repo_root, "provenance-tracker", TRACKER_SRC, log_path)
    _write_fake(repo_root, "spec-reviewer", REVIEWER_SRC, log_path)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)

    entries = _read_log(log_path)

    closures_calls = [e for e in entries if e["call"] == "make_closures"]
    assert len(closures_calls) == 1, entries
    mc = closures_calls[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["seed_type"] == "int"
    assert mc["repo_root"] == str(repo_root)
    assert mc["repo_root_is_path"] is True

    verify_calls = [e for e in entries if e["call"] == "verify"]
    assert len(verify_calls) == 1, entries
    v = verify_calls[0]
    assert v["test_author_tag"] == "SENTINEL-TEST-AUTHOR"
    assert v["judge_tag"] == "SENTINEL-JUDGE"
    assert v["test_author_id"] == mc["test_author_id"]
    assert v["judge_id"] == mc["judge_id"]

    order = [e["call"] for e in entries]
    assert order.index("make_closures") < order.index("verify")