# hotdocs-criterion: sha256:0e57d27bec04076ebac8b7ba522b4e7fffd1bcc84e53dc1e787905647fab37a5
import json
from pathlib import Path

import component_gate_runner


COMMON_HEADER = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': kw}) + '\\n')\n"
    "\n"
)


VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [\n"
    "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'},\n"
    "        ],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


PROVENANCE_CHECKER_SRC = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, repo_root=str(repo_root))\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)


SPEC_BUNDLE_ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    bundle = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'spec': 'BUNDLE-MARKER-SPEC',\n"
    "        'interface': '',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
    "    }\n"
    "    _log('assemble', component_id=component_id, repo_root=str(repo_root), mode=mode,\n"
    "         bundle_id=id(bundle))\n"
    "    return bundle\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)


GENERATION_LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts',\n"
    "         component_id=component_id,\n"
    "         bundle_id=id(bundle),\n"
    "         bundle_spec=(bundle.get('spec') if isinstance(bundle, dict) else getattr(bundle, 'spec', None)),\n"
    "         repo_root=str(repo_root),\n"
    "         repo_root_type=type(repo_root).__name__,\n"
    "         model=model,\n"
    "         mode=mode,\n"
    "         max_attempts=max_attempts,\n"
    "         max_attempts_type=type(max_attempts).__name__,\n"
    "         retry_feedback=retry_feedback,\n"
    "         seed=seed,\n"
    "         seed_type=type(seed).__name__,\n"
    "         llm_backend_id=id(llm_backend),\n"
    "         llm_backend_tag=getattr(llm_backend, 'sentinel_tag', None),\n"
    "         allow_unisolated_exec=allow_unisolated_exec,\n"
    "         allow_unisolated_exec_type=type(allow_unisolated_exec).__name__,\n"
    "         on_attempt_callable=callable(on_attempt))\n"
    "    generation_result = {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'X = 1\\n'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'mode': mode,\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
    "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "               'failed_requirements': [], 'transcript_sha256': None,\n"
    "               'reauthored_tests': []}\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [attempt],\n"
    "        'generation_result': generation_result,\n"
    "        'verification_report': _report(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)


PROVENANCE_TRACKER_SRC = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
)


VERIFIER_ORCHESTRATOR_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id)\n"
    "    return _report(component_id)\n"
)


LICENSE_SCANNER_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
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
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_SCANNER_SRC = (
    "def _result():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'secret_scanner@0.0.0',\n"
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
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root=str(repo_root))\n"
    "    return _result()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    r = _result()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER_SRC = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


SPEC_REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    raise AssertionError('check must not be called')\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


class _SentinelBackend:
    sentinel_tag = "SENTINEL-BACKEND-AC-GATE-002A"

    def __call__(self, prompt, model, **params):
        return {"text": "", "model": model, "backend": "mock", "model_call_error": None}


def _write_fake(repo_root, slug, body, log_path, extra=""):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + COMMON_HEADER + extra + body
    (d / (module_name + ".py")).write_text(src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002a_miss_calls_assemble_then_run_attempts_with_own_parameters(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER_SRC, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER_SRC, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP_SRC, log_path, VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER_SRC, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR_SRC, log_path, VERIFICATION_REPORT_SRC)
    _write_fake(repo_root, "license-scanner", LICENSE_SCANNER_SRC, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SCANNER_SRC, log_path)
    _write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER_SRC, log_path)
    _write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER_SRC, log_path)

    sentinel = _SentinelBackend()

    component_gate_runner.run_component_gates(
        "comp-foo",
        repo_root,
        "m",
        seed=3,
        llm_backend=sentinel,
        retry_feedback=["R-FOO-002"],
        max_attempts=2,
        mode="agentic",
        allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    # assemble then run_attempts, each exactly once
    assert names.count("assemble") == 1, names
    assert names.count("run_attempts") == 1, names
    assert names.index("assemble") < names.index("run_attempts"), names

    assemble_args = entries[names.index("assemble")]["args"]
    run_args = entries[names.index("run_attempts")]["args"]

    # assemble received mode "cold"
    assert assemble_args["mode"] == "cold"
    assert assemble_args["component_id"] == "comp-foo"
    assert assemble_args["repo_root"] == str(repo_root)

    # run_attempts received exactly the documented values
    assert run_args["component_id"] == "comp-foo"
    assert run_args["bundle_id"] == assemble_args["bundle_id"]
    assert run_args["bundle_spec"] == "BUNDLE-MARKER-SPEC"
    assert run_args["repo_root"] == str(repo_root)
    assert run_args["model"] == "m"
    assert run_args["mode"] == "agentic"
    assert run_args["max_attempts"] == 2
    assert run_args["max_attempts_type"] == "int"
    assert run_args["retry_feedback"] == ["R-FOO-002"]
    assert run_args["seed"] == 3
    assert run_args["seed_type"] == "int"
    assert run_args["llm_backend_id"] == id(sentinel)
    assert run_args["llm_backend_tag"] == _SentinelBackend.sentinel_tag
    assert run_args["allow_unisolated_exec"] is True
    assert run_args["allow_unisolated_exec_type"] == "bool"
    assert run_args["on_attempt_callable"] is True