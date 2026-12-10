# hotdocs-criterion: sha256:12f247874697d9b974ac010066d61e232906d976980ca4124a9e913222d70c70
"""AC-GATE-002b: for a sealed component, run_component_gates obtains verify's
closures from generation-loop's make_closures, passing its own model, seed and
repo_root unchanged, and hands exactly the returned callables to verify."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


VERIFICATION_REPORT_SRC = (
    "def _report(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-FOO-001': 'pass'},\n"
    "        'interface_drift': False,\n"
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
    "\n"
)

LICENSE_SRC = (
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
    "\n"
)

SECRET_SRC = (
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
    "\n"
)


def _build_fakes(repo_root, log_path):
    pre = _prelude(log_path)

    provenance_checker = (
        pre
        + VERIFICATION_REPORT_SRC
        + LICENSE_SRC
        + SECRET_SRC
        + "class SealedKey:\n"
        "    def __init__(self, owners, source_path, source_hash, verifier_version):\n"
        "        self.owners = owners\n"
        "        self.source_path = source_path\n"
        "        self.source_hash = source_hash\n"
        "        self.verifier_version = verifier_version\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                              'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                              'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    if component_id == 'comp-foo':\n"
        "        return SealedKey(['pipeline-team'], 'legacy/foo/', 'sha256:' + 'a' * 64, 'verifier-orchestrator@5.0.0')\n"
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
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    _write(repo_root, "provenance-checker", provenance_checker)

    generation_loop = (
        pre
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def _sentinel_test_author(bundle):\n"
        "    _log({'call': 'sentinel_test_author'})\n"
        "    return {'model_call_error': None, 'file': None}\n"
        "_sentinel_test_author.sentinel_tag = 'SENTINEL-TEST-AUTHOR'\n"
        "\n"
        "def _sentinel_judge(bundle):\n"
        "    _log({'call': 'sentinel_judge'})\n"
        "    return {'result': 'pass', 'rationale': None}\n"
        "_sentinel_judge.sentinel_tag = 'SENTINEL-JUDGE'\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model, 'seed': seed,\n"
        "          'seed_type': type(seed).__name__,\n"
        "          'repo_root': str(repo_root), 'repo_root_type': type(repo_root).__name__,\n"
        "          'llm_backend_is_none': llm_backend is None,\n"
        "          'test_author_id': id(_sentinel_test_author), 'judge_id': id(_sentinel_judge)})\n"
        "    return (_sentinel_test_author, _sentinel_judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
    )
    _write(repo_root, "generation-loop", generation_loop)

    verifier = (
        pre
        + VERIFICATION_REPORT_SRC
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'repo_root': str(repo_root),\n"
        "          'judge_tag': getattr(judge, 'sentinel_tag', None),\n"
        "          'test_author_tag': getattr(test_author, 'sentinel_tag', None),\n"
        "          'judge_id': id(judge), 'test_author_id': id(test_author),\n"
        "          'judge_callable': callable(judge), 'test_author_callable': callable(test_author)})\n"
        "    return _report(component_id)\n"
    )
    _write(repo_root, "verifier-orchestrator", verifier)

    license_scanner = (
        pre
        + LICENSE_SRC
        + "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return _license(component_id)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write(repo_root, "license-scanner", license_scanner)

    secret_scanner = (
        pre
        + SECRET_SRC
        + "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return _secret()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log({'call': 'secret_scan_files'})\n"
        "    return _secret()\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root, "secret-scanner", secret_scanner)

    provenance_writer = (
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        "    return None\n"
    )
    _write(repo_root, "provenance-writer", provenance_writer)

    assembler = (
        pre
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + '0' * 64, 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )
    _write(repo_root, "spec-bundle-assembler", assembler)

    tracker = (
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': None, 'verification': None}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(repo_root, "provenance-tracker", tracker)

    reviewer = (
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
    )
    _write(repo_root, "spec-reviewer", reviewer)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_002b_sealed_closures_come_from_make_closures(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    log_path = tmp_path / "calls.log"
    _build_fakes(repo_root, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m", seed=5)
    assert result is not None

    calls = _read_log(log_path)
    names = [c["call"] for c in calls]

    mc = [c for c in calls if c["call"] == "make_closures"]
    assert len(mc) == 1, names
    mc = mc[0]
    assert mc["model"] == "m"
    assert mc["seed"] == 5 and mc["seed_type"] == "int"
    assert mc["repo_root"] == str(repo_root)
    assert mc["repo_root_type"] == type(repo_root).__name__

    vc = [c for c in calls if c["call"] == "verify"]
    assert len(vc) == 1, names
    vc = vc[0]
    assert vc["component_id"] == "comp-foo"
    assert vc["test_author_tag"] == "SENTINEL-TEST-AUTHOR"
    assert vc["judge_tag"] == "SENTINEL-JUDGE"
    assert vc["test_author_id"] == mc["test_author_id"]
    assert vc["judge_id"] == mc["judge_id"]

    assert names.index("make_closures") < names.index("verify")
    assert "run_attempts" not in names