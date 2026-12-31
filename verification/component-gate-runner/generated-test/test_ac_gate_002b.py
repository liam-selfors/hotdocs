# hotdocs-criterion: sha256:e2bce2638799b9e55944bb26459c172cbf13ddc843e48c0e6dcdf1f8da3b1631
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "from types import SimpleNamespace\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _V(component_id):\n"
        "    return {\n"
        "        'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "        'interface_drift': False, 'interface_drift_findings': [],\n"
        "        'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
        "        'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
    )


def _write(repo_root, slug, module, body, log_path):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_prelude(log_path) + body, encoding="utf-8")


PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key', 'component_id': component_id, 'repo_root': str(repo_root)})\n"
    "    return SimpleNamespace(owners=['pipeline-team'], source_path='pipeline/foo/',\n"
    "                           source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key'})\n"
    "    return SimpleNamespace(spec_bundle_hash='sha256:h',\n"
    "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        gate_versions={'verifier': 'v@1'}, assets=[], drivers=[], indirect_code={},\n"
    "        testing_hash='sha256:e')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance'})\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'fn': 'check_sealed_provenance'})\n"
    "    return {'hit': False, 'sealed': True, 'reason': 'no_manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

GENERATION_LOOP = (
    "def _sentinel_test_author(bundle):\n"
    "    return {'model_call_error': None, 'file': None}\n"
    "_sentinel_test_author.hotdocs_sentinel = 'test_author-sentinel'\n"
    "\n"
    "def _sentinel_judge(bundle):\n"
    "    return {'result': 'pass', 'rationale': None}\n"
    "_sentinel_judge.hotdocs_sentinel = 'judge-sentinel'\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures', 'model': model, 'seed': seed,\n"
    "          'seed_type': type(seed).__name__, 'repo_root': str(repo_root),\n"
    "          'llm_backend': repr(llm_backend),\n"
    "          'ta_id': id(_sentinel_test_author), 'j_id': id(_sentinel_judge)})\n"
    "    return (_sentinel_test_author, _sentinel_judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log({'fn': 'run_attempts'})\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                          'failed_requirements': [], 'transcript_sha256': None,\n"
    "                          'reauthored_tests': []}],\n"
    "            'generation_result': {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "                'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "                'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None, 'refused': None,\n"
    "                'retry_feedback': None, 'mode': 'single', 'transcript_sha256': None,\n"
    "                'turns': 1, 'tool_calls': 0, 'isolation': None},\n"
    "            'verification_report': _V(component_id),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log({'fn': 'verify', 'component_id': component_id, 'repo_root': str(repo_root),\n"
    "          'judge_id': id(judge) if judge is not None else None,\n"
    "          'test_author_id': id(test_author) if test_author is not None else None,\n"
    "          'judge_tag': getattr(judge, 'hotdocs_sentinel', None),\n"
    "          'test_author_tag': getattr(test_author, 'hotdocs_sentinel', None),\n"
    "          'mutate': mutate})\n"
    "    return _V(component_id)\n"
)

LICENSE = (
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan'})\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

SECRET = (
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_provenance'})\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance'})\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'fn': 'assemble'})\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log({'fn': 'criterion_headers'})\n"
    "    return {}\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record'})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions'})\n"
    "    return []\n"
)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_from_make_closures_go_to_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write(repo_root, "provenance-checker", "provenance_checker", PROVENANCE_CHECKER, log_path)
    _write(repo_root, "generation-loop", "generation_loop", GENERATION_LOOP, log_path)
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", VERIFIER, log_path)
    _write(repo_root, "license-scanner", "license_scanner", LICENSE, log_path)
    _write(repo_root, "secret-scanner", "secret_scanner", SECRET, log_path)
    _write(repo_root, "provenance-writer", "provenance_writer", WRITER, log_path)
    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", ASSEMBLER, log_path)
    _write(repo_root, "provenance-tracker", "provenance_tracker", TRACKER, log_path)
    _write(repo_root, "spec-reviewer", "spec_reviewer", REVIEWER, log_path)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)

    calls = _read_log(log_path)

    closures = [c for c in calls if c["fn"] == "make_closures"]
    assert len(closures) == 1, calls
    mc = closures[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["seed_type"] == "int"
    assert mc["repo_root"] == str(repo_root)
    assert mc["llm_backend"] == repr(None)

    verifies = [c for c in calls if c["fn"] == "verify"]
    assert len(verifies) == 1, calls
    v = verifies[0]
    assert v["component_id"] == "comp-foo"
    assert v["test_author_tag"] == "test_author-sentinel"
    assert v["judge_tag"] == "judge-sentinel"
    assert v["test_author_id"] == mc["ta_id"]
    assert v["judge_id"] == mc["j_id"]

    fns = [c["fn"] for c in calls]
    assert fns.index("make_closures") < fns.index("verify")