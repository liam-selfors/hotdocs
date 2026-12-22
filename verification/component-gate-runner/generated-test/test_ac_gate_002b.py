# hotdocs-criterion: sha256:8be7ed93571e3eb886c8da0b74ba350c7059b9fa6d7d48cc58131079122f32f6
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(entry):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
)


def _write_fake(repo_root, slug, module_name, log_path, body):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def _verification_report_src():
    return (
        "{'component_id': component_id, 'criteria': [], 'requirement_results': {},"
        " 'interface_drift': False, 'interface_drift_findings': [],"
        " 'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,"
        " 'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],"
        " 'assets': [], 'drivers': [], 'overall': 'pass'}"
    )


def _build_fakes(repo_root, log_path):
    _write_fake(
        repo_root, "provenance-checker", "provenance_checker", log_path,
        "class SealedKey:\n"
        "    def __init__(self, owners, source_path, source_hash, verifier_version):\n"
        "        self.owners = owners\n"
        "        self.source_path = source_path\n"
        "        self.source_hash = source_hash\n"
        "        self.verifier_version = verifier_version\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k, default)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return SealedKey(" + repr(["pipeline-team"]) + ", " + repr("legacy/foo/") + ", "
        + repr("sha256:" + "0" * 64) + ", " + repr("verifier-orchestrator@2.0.0") + ")\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    raise AssertionError('current_provenance_key must not be called for a sealed component')\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    raise AssertionError('check_provenance must not be called for a sealed component')\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )
    _write_fake(
        repo_root, "generation-loop", "generation_loop", log_path,
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def _test_author_sentinel(bundle):\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_test_author_sentinel.sentinel_tag = 'TEST_AUTHOR_SENTINEL'\n"
        "def _judge_sentinel(bundle):\n"
        "    return {'result': 'pass', 'rationale': ''}\n"
        "_judge_sentinel.sentinel_tag = 'JUDGE_SENTINEL'\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model, 'seed': seed,"
        " 'repo_root': str(repo_root), 'llm_backend_is_none': llm_backend is None,"
        " 'test_author_id': id(_test_author_sentinel), 'judge_id': id(_judge_sentinel)})\n"
        "    return (_test_author_sentinel, _judge_sentinel)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log({'call': 'run_attempts'})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],"
        " 'generation_result': None, 'verification_report': None, 'surface_report': None}\n",
    )
    _write_fake(
        repo_root, "verifier-orchestrator", "verifier_orchestrator", log_path,
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id, 'repo_root': str(repo_root),"
        " 'judge_tag': getattr(judge, 'sentinel_tag', None), 'judge_id': id(judge),"
        " 'test_author_tag': getattr(test_author, 'sentinel_tag', None), 'test_author_id': id(test_author)})\n"
        "    return " + _verification_report_src() + "\n",
    )
    _write_fake(
        repo_root, "license-scanner", "license_scanner", log_path,
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',"
        " 'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,"
        " 'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,"
        " 'notification_delivery_error': None, 'cache_hit': False}\n",
    )
    _write_fake(
        repo_root, "secret-scanner", "secret_scanner", log_path,
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',"
        " 'flagged': False, 'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],"
        " 'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n",
    )
    _write_fake(
        repo_root, "provenance-writer", "provenance_writer", log_path,
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n",
    )
    _write_fake(
        repo_root, "spec-bundle-assembler", "spec_bundle_assembler", log_path,
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:00', 'spec': '',"
        " 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},"
        " 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None, 'spec_bundle_parts': {}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion'})\n"
        "    return {}\n",
    )
    _write_fake(
        repo_root, "provenance-tracker", "provenance_tracker", log_path,
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record'})\n"
        "    return {}\n",
    )
    _write_fake(
        repo_root, "spec-reviewer", "spec_reviewer", log_path,
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_come_from_make_closures(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)

    entries = _read_log(log_path)

    mc = [e for e in entries if e["call"] == "make_closures"]
    assert len(mc) == 1, entries
    mc = mc[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["repo_root"] == str(repo_root)
    assert mc["llm_backend_is_none"] is True

    vs = [e for e in entries if e["call"] == "verify"]
    assert len(vs) == 1, entries
    v = vs[0]
    assert v["component_id"] == "comp-foo"
    assert v["judge_tag"] == "JUDGE_SENTINEL"
    assert v["test_author_tag"] == "TEST_AUTHOR_SENTINEL"
    assert v["judge_id"] == mc["judge_id"]
    assert v["test_author_id"] == mc["test_author_id"]

    calls = [e["call"] for e in entries]
    assert calls.index("make_closures") < calls.index("verify")
    assert "run_attempts" not in calls