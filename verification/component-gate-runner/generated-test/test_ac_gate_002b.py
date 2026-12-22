# hotdocs-criterion: sha256:4e3f2e7cb76eeebb2f369efa95e38e0b80f8c98efd88ef10a11e168eea6edd72
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(repo_root, slug, module_name, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def _log_header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(rec):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec) + '\\n')\n"
    )


def _report_src():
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
    )


def _license_src():
    return (
        "def _license(component_id):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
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
    )


def _secret_src():
    return (
        "def _secret():\n"
        "    return {\n"
        "        'scope': 'full',\n"
        "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "        'flagged': False,\n"
        "        'matches': [],\n"
        "        'allowed': [],\n"
        "        'digests': [],\n"
        "        'unused_allowlist_entries': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
    )


def _setup(repo_root, log_path):
    h = _log_header(log_path)

    _write(repo_root, "provenance-checker", "provenance_checker", h + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return types.SimpleNamespace(\n"
        "        owners=['pipeline-team'],\n"
        "        source_path='legacy/foo/',\n"
        "        source_hash='sha256:' + '0' * 64,\n"
        "        verifier_version='verifier-orchestrator@2.0.0',\n"
        "    )\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:00',\n"
        "        spec_bundle_parts={'spec': 'sha256:00', 'dependency_code': 'sha256:00'},\n"
        "        gate_versions={},\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "    )\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "generation-loop", "generation_loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def _sentinel_test_author(bundle):\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_sentinel_test_author.sentinel = 'TEST_AUTHOR_SENTINEL'\n"
        "def _sentinel_judge(bundle):\n"
        "    return {'result': 'pass', 'rationale': None}\n"
        "_sentinel_judge.sentinel = 'JUDGE_SENTINEL'\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model_repr': repr(model), 'seed_repr': repr(seed),\n"
        "          'repo_root': str(repo_root), 'repo_root_is_path': hasattr(repo_root, 'joinpath'),\n"
        "          'test_author_id': id(_sentinel_test_author), 'judge_id': id(_sentinel_judge)})\n"
        "    return (_sentinel_test_author, _sentinel_judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts'})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", h + _report_src() + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'judge_id': id(judge), 'test_author_id': id(test_author),\n"
        "          'judge_sentinel': getattr(judge, 'sentinel', None),\n"
        "          'test_author_sentinel': getattr(test_author, 'sentinel', None),\n"
        "          'judge_callable': callable(judge), 'test_author_callable': callable(test_author)})\n"
        "    return _report(component_id)\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", h + _license_src() + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return _license(component_id)\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", h + _secret_src() + (
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return _secret()\n"
        "def scan_files(paths, repo_root=None):\n"
        "    r = _secret()\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", h + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", h + (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': None, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:00', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:00', 'dependency_code': 'sha256:00'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", h + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_come_from_make_closures(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _setup(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)
    assert result is not None

    calls = _read_log(log_path)
    names = [c["call"] for c in calls]

    mc = [c for c in calls if c["call"] == "make_closures"]
    assert len(mc) == 1, names
    mc = mc[0]
    assert mc["model_repr"] == repr("m")
    assert mc["seed_repr"] == repr(5)
    assert mc["repo_root"] == str(repo_root)
    assert mc["repo_root_is_path"] is True

    vr = [c for c in calls if c["call"] == "verify"]
    assert len(vr) == 1, names
    vr = vr[0]
    assert vr["component_id"] == "comp-foo"
    assert vr["test_author_sentinel"] == "TEST_AUTHOR_SENTINEL"
    assert vr["judge_sentinel"] == "JUDGE_SENTINEL"
    assert vr["test_author_id"] == mc["test_author_id"]
    assert vr["judge_id"] == mc["judge_id"]
    assert vr["test_author_callable"] is True
    assert vr["judge_callable"] is True

    assert names.index("make_closures") < names.index("verify")
    assert "run_attempts" not in names