# hotdocs-criterion: sha256:e518ce30755049cba031472342853224c98d74ed2ff92f73c3d433692149d9ed
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, **info):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(dict(call=name, **info)) + '\\n')\n"
)


def write_fake(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


ERROR = {"category": "timeout", "message": "t"}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": ERROR,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

ATTEMPTS = [
    {
        "number": 1,
        "outcome": "generation_failed",
        "retry_feedback": [],
        "error_category": "timeout",
        "surface_ok": None,
        "overall": None,
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
]

LOOP_RESULT = {
    "passed": False,
    "stop_reason": "not_retried",
    "attempts": ATTEMPTS,
    "generation_result": GENERATION_RESULT,
    "verification_report": None,
    "surface_report": None,
}

LICENSE = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
    "evaluated": False,
    "reason": "no-reference-corpus",
    "similarity_score": None,
    "block_threshold": None,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SECRET = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

REPORT = {
    "component_id": "comp-foo",
    "criteria": [],
    "requirement_results": {},
    "interface_drift": False,
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}


def build_fakes(repo_root, log_path):
    write_fake(repo_root, "provenance-checker", (
        "import types\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return types.SimpleNamespace(spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:1', 'dependency_code': 'sha256:2'},\n"
        "        gate_versions={'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                       'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'},\n"
        "        assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ), log_path)
    write_fake(repo_root, "spec-reviewer", (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)
    write_fake(repo_root, "spec-bundle-assembler", (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ), log_path)
    write_fake(repo_root, "generation-loop", (
        "RESULT = " + repr(LOOP_RESULT) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': None})\n"
    ), log_path)
    write_fake(repo_root, "provenance-tracker", (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ), log_path)
    write_fake(repo_root, "verifier-orchestrator", (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(REPORT) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return REPORT\n"
    ), log_path)
    write_fake(repo_root, "license-scanner", (
        "RESULT = " + repr(LICENSE) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    ), log_path)
    write_fake(repo_root, "secret-scanner", (
        "RESULT = " + repr(SECRET) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ), log_path)
    write_fake(repo_root, "provenance-writer", (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
    ), log_path)


def test_ac_gate_003c_model_call_error_blocks(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_call_error"
    assert field(result, "model_call_error") == {"category": "timeout", "message": "t"}
    assert field(result, "verification") is None
    assert field(result, "attempts") == ATTEMPTS

    calls = [entry["call"] for entry in read_log(log_path)]
    assert calls.count("run_attempts") == 1
    assert "write_provenance" not in calls
    assert "make_closures" not in calls