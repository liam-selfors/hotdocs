# hotdocs-criterion: sha256:ff933bb082ec182941cf9b5d264b4471260413f4791fd7cd138ff5a6e88cffc5
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _log_helper(log_path):
    return (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(name, data):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'data': data}, default=repr) + '\\n')\n"
        "\n"
    )


def _write_fake(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


COMMON_VALUES = (
    "SPEC_HASH = 'sha256:' + 'a' * 64\n"
    "SPEC_PARTS = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
    "GATE_VERSIONS = {\n"
    "    'compiler': 'criterion-compiler@1.0.0',\n"
    "    'generated_test': 'generated_test@1.0.0',\n"
    "    'verifier': 'verifier-orchestrator@5.0.0',\n"
    "    'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "    'secret_scanner': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
    "    'generator': 'generator@3.0.0+v11',\n"
    "}\n"
    "ASSETS = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "           'adapter_sha256': 'sha256:' + 'd' * 64,\n"
    "           'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
    "def _verification_report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': list(ASSETS),\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


def _build_fakes(repo_root, log_path):
    helper = _log_helper(log_path) + COMMON_VALUES

    _write_fake(repo_root, "provenance-checker", helper + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_HASH\n"
        "        self.spec_bundle_parts = dict(SPEC_PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = list(ASSETS)\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', {'component_id': component_id})\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write_fake(repo_root, "spec-bundle-assembler", helper + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    bundle = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': SPEC_HASH,\n"
        "        'spec': 'spec text',\n"
        "        'interface': 'interface text',\n"
        "        'constraints': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': dict(SPEC_PARTS),\n"
        "        'marker': 'assembled-bundle-marker',\n"
        "    }\n"
        "    _log('assemble', {'component_id': component_id, 'repo_root': str(repo_root),\n"
        "                      'mode': mode, 'bundle_id': id(bundle)})\n"
        "    return bundle\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write_fake(repo_root, "generation-loop", helper + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    marker = None\n"
        "    try:\n"
        "        marker = bundle['marker']\n"
        "    except Exception:\n"
        "        marker = getattr(bundle, 'marker', None)\n"
        "    _log('run_attempts', {\n"
        "        'component_id': component_id,\n"
        "        'bundle_id': id(bundle),\n"
        "        'bundle_marker': marker,\n"
        "        'repo_root': str(repo_root),\n"
        "        'repo_root_type': type(repo_root).__name__,\n"
        "        'model': model,\n"
        "        'mode': mode,\n"
        "        'max_attempts': max_attempts,\n"
        "        'max_attempts_type': type(max_attempts).__name__,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'seed': seed,\n"
        "        'seed_type': type(seed).__name__,\n"
        "        'llm_backend_id': id(llm_backend),\n"
        "        'allow_unisolated_exec': allow_unisolated_exec,\n"
        "        'allow_unisolated_exec_type': type(allow_unisolated_exec).__name__,\n"
        "        'on_attempt_callable': callable(on_attempt),\n"
        "    })\n"
        "    generation_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': SPEC_HASH, 'model': model,\n"
        "        'prompt_version': 'v11', 'cache_hit': False,\n"
        "        'files': {'foo.py': 'def foo():\\n    return 1\\n'},\n"
        "        'model_call_error': None, 'refused': None, 'retry_feedback': retry_feedback,\n"
        "        'mode': mode, 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    return {\n"
        "        'passed': True,\n"
        "        'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
        "                      'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                      'failed_requirements': [], 'transcript_sha256': None,\n"
        "                      'reauthored_tests': []}],\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': _verification_report(component_id),\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', {'model': model, 'seed': seed})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    ))

    _write_fake(repo_root, "provenance-tracker", helper + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', {'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness', {})\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', {'component_id': component_id})\n"
        "    return []\n"
    ))

    _write_fake(repo_root, "verifier-orchestrator", helper + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', {'component_id': component_id})\n"
        "    return _verification_report(component_id)\n"
    ))

    _write_fake(repo_root, "license-scanner", helper + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', {'component_id': component_id})\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write_fake(repo_root, "secret-scanner", helper + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', {})\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files', {})\n"
        "    return scan(repo_root)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write_fake(repo_root, "provenance-writer", helper + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id})\n"
        "    return None\n"
    ))

    _write_fake(repo_root, "spec-reviewer", helper + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', {'component_id': component_id})\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', {})\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    entries = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


class _SentinelBackend:
    def __call__(self, prompt, model, **params):
        raise AssertionError("the sentinel backend must not be called by run_component_gates")


def test_ac_gate_002a_miss_calls_assemble_cold_then_run_attempts_with_own_parameters(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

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

    # assemble, then run_attempts
    relevant = [n for n in names if n in ("assemble", "run_attempts")]
    assert relevant == ["assemble", "run_attempts"], names
    assert names.index("assemble") < names.index("run_attempts"), names

    assemble_data = next(e["data"] for e in entries if e["call"] == "assemble")
    run_data = next(e["data"] for e in entries if e["call"] == "run_attempts")

    # assemble received mode "cold"
    assert assemble_data["mode"] == "cold"
    assert assemble_data["component_id"] == "comp-foo"
    assert assemble_data["repo_root"] == str(repo_root)

    # run_attempts received exactly the documented arguments
    assert run_data["component_id"] == "comp-foo"
    assert run_data["bundle_id"] == assemble_data["bundle_id"]
    assert run_data["bundle_marker"] == "assembled-bundle-marker"
    assert run_data["repo_root"] == str(repo_root)
    assert run_data["model"] == "m"
    assert run_data["mode"] == "agentic"
    assert run_data["max_attempts"] == 2
    assert run_data["max_attempts_type"] == "int"
    assert run_data["retry_feedback"] == ["R-FOO-002"]
    assert run_data["seed"] == 3
    assert run_data["seed_type"] == "int"
    assert run_data["llm_backend_id"] == id(sentinel)
    assert run_data["allow_unisolated_exec"] is True
    assert run_data["allow_unisolated_exec_type"] == "bool"
    assert run_data["on_attempt_callable"] is True