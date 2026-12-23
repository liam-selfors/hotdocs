# hotdocs-criterion: sha256:8998cc55c410cd9c2e03eafabaf20bc21d9bd5f1c97f8310587f8b3510a9be9f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "LOG = {log!r}\n"
    "def _log(name):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': name}) + '\\n')\n"
)


def prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': name}) + '\\n')\n"
    )


VERIFICATION_REPORT = {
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

LICENSE_RESULT = {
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

SECRET_RESULT = {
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

SOURCE_HASH = "sha256:" + "0" * 64

HIT_RESULT = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": SOURCE_HASH,
    "written_at": "2026-11-02T00:00:00Z",
}

MISS_RESULT = {
    "hit": False,
    "sealed": True,
    "reason": "source_hash differs",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(root, log_path, sealed_check_result):
    root.mkdir(parents=True, exist_ok=True)
    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n# Foo\n",
    )
    pre = prelude(log_path)
    gen = root / "gen"

    write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "class SealedKey:\n"
        "    def __init__(self, owners, source_path, source_hash, verifier_version):\n"
        "        self.owners = owners\n"
        "        self.source_path = source_path\n"
        "        self.source_hash = source_hash\n"
        "        self.verifier_version = verifier_version\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}\n"
        "        self.gate_versions = {}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return SealedKey(['pipeline-team'], 'legacy/foo/', "
        + repr(SOURCE_HASH)
        + ", 'verifier-orchestrator@2.0.0')\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return " + repr(sealed_check_result) + "\n",
    )

    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {}\n",
    )

    write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': [],\n"
        "            'generation_result': None, 'verification_report': None, 'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n",
    )

    write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
    )

    write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n",
    )

    write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )

    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': 'x', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
        "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n",
    )

    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n",
    )
    return root


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["fn"] for line in log_path.read_text().splitlines() if line.strip()]


def test_reverify_only_sealed_hit_short_circuits(tmp_path):
    log = tmp_path / "hit.log"
    repo_root = build_repo(tmp_path / "hit_repo", log, HIT_RESULT)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == {"overall": "pass"}

    calls = read_calls(log)
    assert "check_sealed_provenance" in calls
    for name in (
        "verify",
        "make_closures",
        "license_scan",
        "secret_scan",
        "write_sealed_provenance",
    ):
        assert name not in calls, (name, calls)


def test_reverify_only_sealed_miss_runs_sealed_steps(tmp_path):
    log = tmp_path / "miss.log"
    repo_root = build_repo(tmp_path / "miss_repo", log, MISS_RESULT)

    component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )

    calls = read_calls(log)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls


def test_sealed_hit_without_reverify_only_runs_sealed_steps(tmp_path):
    log = tmp_path / "plain.log"
    repo_root = build_repo(tmp_path / "plain_repo", log, HIT_RESULT)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log)
    assert calls.count("verify") == 1, calls
    assert calls.count("write_sealed_provenance") == 1, calls