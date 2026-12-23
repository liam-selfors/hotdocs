# hotdocs-criterion: sha256:abab217e7643d36d3f7600d8a0c8691646f79fbb343f6b4ba589d72f4e5f6cb4
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "import types\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    entry = dict(kw)\n"
        "    entry['call'] = name\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
    )


_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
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


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log_path):
    pre = _prelude(log_path)

    _write(repo_root, "provenance-checker", pre + _REPORT_SRC + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return types.SimpleNamespace(\n"
        "        owners=['pipeline-team'],\n"
        "        source_path='legacy/foo/',\n"
        "        source_hash='sha256:' + '0' * 64,\n"
        "        verifier_version='verifier-orchestrator@2.0.0',\n"
        "    )\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:' + 'a' * 64,\n"
        "        spec_bundle_parts={'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "        gate_versions={'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                       'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'},\n"
        "        assets=[], drivers=[],\n"
        "    )\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "generation-loop", pre + (
        "def _sentinel_test_author(bundle):\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_sentinel_test_author.sentinel_tag = 'SENTINEL-TEST-AUTHOR'\n"
        "def _sentinel_judge(bundle):\n"
        "    return {'result': 'pass', 'rationale': None}\n"
        "_sentinel_judge.sentinel_tag = 'SENTINEL-JUDGE'\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed,\n"
        "         seed_is_bool=isinstance(seed, bool),\n"
        "         repo_root=str(repo_root),\n"
        "         llm_backend_is_none=llm_backend is None,\n"
        "         test_author_id=id(_sentinel_test_author),\n"
        "         judge_id=id(_sentinel_judge))\n"
        "    return (_sentinel_test_author, _sentinel_judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None,\n"
        "            'surface_report': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + _REPORT_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id,\n"
        "         judge_id=id(judge), test_author_id=id(test_author),\n"
        "         judge_tag=getattr(judge, 'sentinel_tag', None),\n"
        "         test_author_tag=getattr(test_author, 'sentinel_tag', None))\n"
        "    return _report(component_id)\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_sealed_component_passes_make_closures_results_to_verify(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)

    calls = _read_log(log_path)
    names = [c["call"] for c in calls]

    make_calls = [c for c in calls if c["call"] == "make_closures"]
    verify_calls = [c for c in calls if c["call"] == "verify"]

    assert len(make_calls) == 1, names
    assert len(verify_calls) == 1, names
    assert "run_attempts" not in names, names

    mc = make_calls[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5
    assert mc["seed_is_bool"] is False
    assert mc["repo_root"] == str(repo_root)
    assert mc["llm_backend_is_none"] is True

    vc = verify_calls[0]
    assert vc["component_id"] == "comp-foo"
    assert vc["judge_id"] == mc["judge_id"]
    assert vc["test_author_id"] == mc["test_author_id"]
    assert vc["judge_tag"] == "SENTINEL-JUDGE"
    assert vc["test_author_tag"] == "SENTINEL-TEST-AUTHOR"

    assert names.index("make_closures") < names.index("verify")