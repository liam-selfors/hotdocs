# hotdocs-criterion: sha256:bbdcc9a457c3952d049a92af830340e1ae1e1f463cfbaf6689f7772ebf1d9464
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    kw['call'] = name\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(kw, default=repr) + '\\n')\n"
        "\n"
    )


VR_SRC = (
    "def _vr(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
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

LICENSE_SRC = (
    "def _lic(component_id):\n"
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
)

SECRET_SRC = (
    "def _sec(scope='full'):\n"
    "    return {\n"
    "        'scope': scope,\n"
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
    "\n"
)

GEN_RESULT_SRC = (
    "def _gen(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:abc123',\n"
    "        'model': 'm',\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'files': {'foo.py': 'x = 1\\n'},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': ['R-FOO-002'],\n"
    "        'mode': 'agentic',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "\n"
)


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _install_fakes(repo_root, log_path):
    h = _header(log_path)

    _write(repo_root, "provenance-checker", h + VR_SRC + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc123'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'}\n"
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
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    b = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:abc123',\n"
        "        'spec': 'spec text',\n"
        "        'interface': 'interface text',\n"
        "        'constraints': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'},\n"
        "    }\n"
        "    _log('assemble', component_id=component_id, repo_root=str(repo_root),\n"
        "         mode=mode, bundle_id=id(b))\n"
        "    return b\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", h + VR_SRC + GEN_RESULT_SRC + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    bh = bundle.get('spec_bundle_hash') if isinstance(bundle, dict) else getattr(bundle, 'spec_bundle_hash', None)\n"
        "    _log('run_attempts', component_id=component_id, bundle_id=id(bundle), bundle_hash=bh,\n"
        "         repo_root=str(repo_root), repo_root_type=type(repo_root).__name__,\n"
        "         model=model, mode=mode, max_attempts=max_attempts,\n"
        "         retry_feedback=retry_feedback, seed=seed, llm_backend_id=id(llm_backend),\n"
        "         allow_unisolated_exec=allow_unisolated_exec,\n"
        "         on_attempt_callable=callable(on_attempt))\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': ['R-FOO-002'],\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': _gen(component_id),\n"
        "        'verification_report': _vr(component_id),\n"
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
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id)\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + VR_SRC + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return _vr(component_id)\n"
    ))

    _write(repo_root, "license-scanner", h + LICENSE_SRC + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return _lic(component_id)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", h + SECRET_SRC + (
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _sec('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return _sec('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002a_miss_assembles_cold_then_runs_attempts_with_own_params(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _install_fakes(repo_root, log_path)

    def sentinel_backend(prompt, model, **params):
        return {"text": "", "model": model, "backend": "mock", "model_call_error": None}

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", seed=3,
        llm_backend=sentinel_backend, retry_feedback=["R-FOO-002"],
        max_attempts=2, mode="agentic", allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    assert names.count("assemble") == 1, names
    assert names.count("run_attempts") == 1, names
    assert names.index("assemble") < names.index("run_attempts"), names
    assert "make_closures" not in names, names

    asm = entries[names.index("assemble")]
    assert asm["component_id"] == "comp-foo"
    assert asm["mode"] == "cold"
    assert asm["repo_root"] == str(repo_root)

    ra = entries[names.index("run_attempts")]
    assert ra["component_id"] == "comp-foo"
    assert ra["bundle_id"] == asm["bundle_id"]
    assert ra["bundle_hash"] == "sha256:abc123"
    assert ra["repo_root"] == str(repo_root)
    assert ra["repo_root_type"] == type(repo_root).__name__
    assert ra["model"] == "m"
    assert ra["mode"] == "agentic"
    assert ra["max_attempts"] == 2
    assert ra["retry_feedback"] == ["R-FOO-002"]
    assert ra["seed"] == 3
    assert ra["llm_backend_id"] == id(sentinel_backend)
    assert ra["allow_unisolated_exec"] is True
    assert ra["on_attempt_callable"] is True