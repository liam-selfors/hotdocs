# hotdocs-criterion: sha256:0cf90ddc25afbb63741e6dc8f5037fd61dbb85f79607bf0b4ba328224da4aec0
"""AC-GATE-002a: on a provenance miss, run_component_gates calls
spec-bundle-assembler's cold-mode assemble, then generation-loop's
run_attempts once with that bundle and its own parameters unchanged."""

import json
from pathlib import Path

import component_gate_runner


def _header(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _write_fake(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


VERIFICATION_REPORT_SRC = (
    "{'component_id': 'comp-foo',\n"
    " 'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    " 'requirement_results': {'R-FOO-001': 'pass'},\n"
    " 'interface_drift': False,\n"
    " 'interface_drift_findings': [],\n"
    " 'mutation_score': 0.92,\n"
    " 'mutation_error': None,\n"
    " 'mutation_threshold': 0.8,\n"
    " 'mutation_mutants': 25,\n"
    " 'mutation_killed': 23,\n"
    " 'mutation_survivors': [],\n"
    " 'assets': [],\n"
    " 'drivers': [],\n"
    " 'overall': 'pass'}"
)


def _build_fakes(repo_root, log_path):
    h = _header(log_path)

    provenance_checker = h + (
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0',\n"
        "                              'generated_test': 'generated_test@1.0.0',\n"
        "                              'verifier': 'verifier-orchestrator@2.0.0',\n"
        "                              'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                              'secret_scanner': 'secret_scanner@0.0.0',\n"
        "                              'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'},\n"
        "                        'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    )
    _write_fake(repo_root, "provenance-checker", provenance_checker)

    assembler = h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    bundle = {'component_id': component_id,\n"
        "              'spec_bundle_hash': 'sha256:abc',\n"
        "              'spec': 'MARKER-SPEC',\n"
        "              'interface': '',\n"
        "              'constraints': '',\n"
        "              'dependency_interfaces': {},\n"
        "              'dependency_context': {},\n"
        "              'dependency_usage': {},\n"
        "              'vars': {},\n"
        "              'glossary': '',\n"
        "              'hint_code': None,\n"
        "              'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode,\n"
        "          'repo_root': str(repo_root), 'bundle_id': id(bundle)})\n"
        "    return bundle\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion', 'component_id': component_id})\n"
        "    raise PreconditionFailure('not used')\n"
    )
    _write_fake(repo_root, "spec-bundle-assembler", assembler)

    reviewer = h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
    )
    _write_fake(repo_root, "spec-reviewer", reviewer)

    loop = h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id,\n"
        "          'bundle_id': id(bundle),\n"
        "          'bundle_spec': (bundle.get('spec') if isinstance(bundle, dict) else getattr(bundle, 'spec', None)),\n"
        "          'repo_root': str(repo_root), 'repo_root_type': type(repo_root).__name__,\n"
        "          'model': model, 'mode': mode, 'max_attempts': max_attempts,\n"
        "          'retry_feedback': retry_feedback, 'seed': seed,\n"
        "          'llm_backend_id': id(llm_backend),\n"
        "          'allow_unisolated_exec': allow_unisolated_exec,\n"
        "          'on_attempt_callable': callable(on_attempt)})\n"
        "    generation_result = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
        "                         'model': model, 'prompt_version': 'v12', 'cache_hit': False,\n"
        "                         'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
        "                         'refused': None, 'retry_feedback': retry_feedback,\n"
        "                         'mode': mode, 'transcript_sha256': None, 'turns': 1,\n"
        "                         'tool_calls': 0, 'isolation': None}\n"
        "    verification_report = " + VERIFICATION_REPORT_SRC + "\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [{'number': 1, 'outcome': 'passed', 'retry_feedback': list(retry_feedback or []),\n"
        "                          'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "                          'failed_requirements': [], 'transcript_sha256': None,\n"
        "                          'reauthored_tests': []}],\n"
        "            'generation_result': generation_result,\n"
        "            'verification_report': verification_report,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    )
    _write_fake(repo_root, "generation-loop", loop)

    tracker = h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write_fake(repo_root, "provenance-tracker", tracker)

    verifier = h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id})\n"
        "    return " + VERIFICATION_REPORT_SRC + "\n"
    )
    _write_fake(repo_root, "verifier-orchestrator", verifier)

    license_scanner = h + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None, 'blocked': False,\n"
        "            'matches': [], 'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write_fake(repo_root, "license-scanner", license_scanner)

    secret_scanner = h + (
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write_fake(repo_root, "secret-scanner", secret_scanner)

    writer = h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        "    return None\n"
    )
    _write_fake(repo_root, "provenance-writer", writer)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_002a_miss_calls_cold_assemble_then_run_attempts_with_own_params(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    def sentinel_backend(prompt, model, **params):
        return {"text": "", "model": model, "backend": "mock", "model_call_error": None}

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", seed=3,
        llm_backend=sentinel_backend, retry_feedback=["R-FOO-002"],
        max_attempts=2, mode="agentic", allow_unisolated_exec=True,
    )

    entries = _read_log(log_path)
    names = [e["call"] for e in entries]

    assemble_idx = [i for i, n in enumerate(names) if n == "assemble"]
    run_idx = [i for i, n in enumerate(names) if n == "run_attempts"]
    assert len(assemble_idx) == 1, names
    assert len(run_idx) == 1, names
    assert assemble_idx[0] < run_idx[0], names

    assemble_entry = entries[assemble_idx[0]]
    assert assemble_entry["mode"] == "cold"
    assert assemble_entry["component_id"] == "comp-foo"

    run = entries[run_idx[0]]
    assert run["component_id"] == "comp-foo"
    assert run["bundle_id"] == assemble_entry["bundle_id"]
    assert run["bundle_spec"] == "MARKER-SPEC"
    assert run["repo_root"] == str(repo_root)
    assert run["model"] == "m"
    assert run["mode"] == "agentic"
    assert run["max_attempts"] == 2
    assert run["retry_feedback"] == ["R-FOO-002"]
    assert run["seed"] == 3
    assert run["llm_backend_id"] == id(sentinel_backend)
    assert run["allow_unisolated_exec"] is True
    assert run["on_attempt_callable"] is True