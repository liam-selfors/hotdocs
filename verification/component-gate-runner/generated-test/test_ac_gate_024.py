# hotdocs-criterion: sha256:4bec88b75b08d7a82c13e5f8f68736931c312b9c74b3109e11296f79d197df7f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SOURCE_HASH = "sha256:" + "0" * 64
OWNERS = ["pipeline-team"]
SOURCE_PATH = "legacy/foo/"
VERIFIER_VERSION = "verifier-orchestrator@2.0.0"

LICENSE_SCAN = {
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

SECRET_SCAN = {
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

VERIFY_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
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


def _log_header(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def write_standins(repo_root, log_path, hit, reason):
    header = _log_header(log_path)

    if hit:
        sealed_result = {
            "hit": True,
            "sealed": True,
            "reason": None,
            "verification_report": {"overall": "pass"},
            "license_scan": None,
            "secret_scan": None,
            "owners": OWNERS,
            "source_hash": SOURCE_HASH,
            "written_at": "2026-11-02T00:00:00Z",
        }
    else:
        sealed_result = {
            "hit": False,
            "sealed": True,
            "reason": reason,
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "owners": None,
            "source_hash": None,
            "written_at": None,
        }

    _write(
        repo_root,
        "provenance-checker",
        header
        + "class SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = " + repr(OWNERS) + "\n"
        "        self.source_path = " + repr(SOURCE_PATH) + "\n"
        "        self.source_hash = " + repr(SOURCE_HASH) + "\n"
        "        self.verifier_version = " + repr(VERIFIER_VERSION) + "\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return SealedKey()\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return " + repr(sealed_result) + "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n",
    )

    _write(
        repo_root,
        "spec-bundle-assembler",
        header
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {}\n",
    )

    _write(
        repo_root,
        "generation-loop",
        header
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n",
    )

    _write(
        repo_root,
        "provenance-tracker",
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': 'x', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
        "            'spec_bundle_hash': spec_bundle_hash, 'generation': None, 'verification': None}\n",
    )

    _write(
        repo_root,
        "verifier-orchestrator",
        header
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFY_REPORT) + "\n",
    )

    _write(
        repo_root,
        "license-scanner",
        header
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        repo_root,
        "secret-scanner",
        header
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n",
    )

    _write(
        repo_root,
        "provenance-writer",
        header
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )

    _write(
        repo_root,
        "spec-reviewer",
        header
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def _setup(tmp_path, name, hit, reason):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + ".log")
    write_standins(repo_root, log_path, hit, reason)
    return repo_root, log_path


def test_reverify_only_sealed_hit_short_circuits(tmp_path):
    repo_root, log_path = _setup(tmp_path, "hit", True, None)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == {"overall": "pass"}

    calls = read_log(log_path)
    assert "check_sealed_provenance" in calls
    for name in (
        "verify",
        "make_closures",
        "license_scan",
        "secret_scan",
        "write_sealed_provenance",
        "assemble",
        "run_attempts",
    ):
        assert name not in calls, (name, calls)


def test_reverify_only_sealed_miss_reverifies(tmp_path):
    repo_root, log_path = _setup(tmp_path, "miss", False, "source_hash differs")

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    calls = read_log(log_path)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls
    assert "run_attempts" not in calls
    assert "assemble" not in calls


def test_sealed_hit_without_reverify_only_runs_as_usual(tmp_path):
    repo_root, log_path = _setup(tmp_path, "plain", True, None)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls