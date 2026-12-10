# hotdocs-criterion: sha256:99b4d5d49a15430010c3bd4fa3d475288d1f1da03a1a2ecbeb4867555705442f
import json
from pathlib import Path

import component_gate_runner


SENTINEL_TOKEN = "sentinel-backend-ac-gate-002a"


class SentinelBackend:
    sentinel_token = SENTINEL_TOKEN

    def __call__(self, prompt, model, **params):
        return {"text": "", "model": model, "backend": "mock", "model_call_error": None}


def _header(log_path):
    return (
        "import json\n"
        "import types\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    entry = {'call': name}\n"
        "    entry.update(kw)\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
    )


def _write(repo_root, slug, body, log_path):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(_header(log_path) + body)


VERIFICATION_REPORT_SRC = (
    "def _report():\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'mutation_score': 0.9,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 9,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)


PROVENANCE_CHECKER_SRC = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return types.SimpleNamespace(\n"
    "        spec_bundle_hash='sha256:abc123',\n"
    "        spec_bundle_parts={'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'},\n"
    "        gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
    "                       'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "                       'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'},\n"
    "        assets=[], drivers=[])\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
)


SPEC_REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
)


ASSEMBLER_SRC = (
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:abc123',\n"
    "        'spec': 'assembled-bundle-marker-002a',\n"
    "        'interface': '',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'},\n"
    "    }\n"
    "    _log('assemble', component_id=component_id, repo_root=repr(repo_root), mode=mode, bundle_id=id(bundle))\n"
    "    return bundle\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '',\n"
    "            'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
)


GENERATION_LOOP_SRC = VERIFICATION_REPORT_SRC + (
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    marker = None\n"
    "    try:\n"
    "        marker = bundle['spec']\n"
    "    except Exception:\n"
    "        marker = getattr(bundle, 'spec', None)\n"
    "    _log('run_attempts', component_id=component_id, bundle_id=id(bundle), bundle_marker=marker,\n"
    "         repo_root=repr(repo_root), model=model, mode=mode, max_attempts=max_attempts,\n"
    "         retry_feedback=retry_feedback, seed=seed,\n"
    "         backend_token=getattr(llm_backend, 'sentinel_token', None),\n"
    "         allow_unisolated_exec=allow_unisolated_exec, on_attempt_callable=callable(on_attempt))\n"
    "    generation_result = {\n"
    "        'component_id': component_id, 'spec_bundle_hash': 'sha256:abc123', 'model': model,\n"
    "        'prompt_version': 'v11', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
    "        'model_call_error': None, 'refused': None, 'retry_feedback': retry_feedback,\n"
    "        'mode': mode, 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
    "    }\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
    "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "                      'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report(),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model)\n"
    "    return (lambda bundle: {'model_call_error': None, 'file': None}, lambda bundle: {'result': 'pass'})\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)


TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)


VERIFIER_SRC = VERIFICATION_REPORT_SRC + (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report()\n"
)


LICENSE_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
    "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_SRC = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'full', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
)


WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002a_miss_calls_assemble_then_run_attempts_with_own_parameters(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write(repo_root, "provenance-checker", PROVENANCE_CHECKER_SRC, log_path)
    _write(repo_root, "spec-reviewer", SPEC_REVIEWER_SRC, log_path)
    _write(repo_root, "spec-bundle-assembler", ASSEMBLER_SRC, log_path)
    _write(repo_root, "generation-loop", GENERATION_LOOP_SRC, log_path)
    _write(repo_root, "provenance-tracker", TRACKER_SRC, log_path)
    _write(repo_root, "verifier-orchestrator", VERIFIER_SRC, log_path)
    _write(repo_root, "license-scanner", LICENSE_SRC, log_path)
    _write(repo_root, "secret-scanner", SECRET_SRC, log_path)
    _write(repo_root, "provenance-writer", WRITER_SRC, log_path)

    backend = SentinelBackend()

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", seed=3,
        llm_backend=backend, retry_feedback=["R-FOO-002"],
        max_attempts=2, mode="agentic", allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    assert "assemble" in names, names
    assert names.count("run_attempts") == 1, names
    assert names.index("assemble") < names.index("run_attempts"), names
    assert "make_closures" not in names, names

    assemble_entry = next(e for e in entries if e["call"] == "assemble")
    assert assemble_entry["mode"] == "cold"

    ra = next(e for e in entries if e["call"] == "run_attempts")
    assert ra["component_id"] == "comp-foo"
    assert ra["bundle_id"] == assemble_entry["bundle_id"]
    assert ra["bundle_marker"] == "assembled-bundle-marker-002a"
    assert ra["repo_root"] == repr(repo_root)
    assert ra["model"] == "m"
    assert ra["mode"] == "agentic"
    assert ra["max_attempts"] == 2
    assert ra["retry_feedback"] == ["R-FOO-002"]
    assert ra["seed"] == 3
    assert ra["backend_token"] == SENTINEL_TOKEN
    assert ra["allow_unisolated_exec"] is True
    assert ra["on_attempt_callable"] is True