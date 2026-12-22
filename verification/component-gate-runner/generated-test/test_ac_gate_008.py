# hotdocs-criterion: sha256:15ac78828ad648a02725769100f16aa2e9cde42545646fdccc8dea858315f5b8
"""AC-GATE-008: on a non-sealed miss, every attempt is recorded through
provenance-tracker's write_attempt_record with that attempt's results and
the provenance key's spec_bundle_hash; an exception from that call never
changes run_component_gates' result."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_HASH = "sha256:k"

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

G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m-first",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "cut off"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

G2 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": SPEC_HASH,
    "model": "m-second",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "def foo():\n    return 2\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

R2 = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": ["foo.py:2: 2 -> 3"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

A1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "truncated_response", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

A2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def build_repo(repo_root, log_dir, calls, tracker_raises):
    repo_root = Path(repo_root)
    (repo_root / "specs" / "components" / "foo" / "acceptance").mkdir(parents=True, exist_ok=True)
    (repo_root / "specs" / "components" / "foo" / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\n---\n\n# Foo\n"
    )
    general_log = str(Path(log_dir) / "calls.log")
    record_log = str(Path(log_dir) / "records.log")

    log_fn = (
        "import json\n"
        "LOG = " + repr(general_log) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(name + '\\n')\n"
    )

    write_module(repo_root, "provenance-checker", log_fn + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:aa", "dependency_code": "sha256:bb"}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0",
            "generator": "generator@3.0.0+v1",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    write_module(repo_root, "spec-reviewer", log_fn + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_module(repo_root, "spec-bundle-assembler", log_fn + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_module(repo_root, "generation-loop", log_fn + (
        "CALLS = " + repr(calls) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    attempts = []\n"
        "    last_g = None\n"
        "    last_r = None\n"
        "    for attempt, g, r in CALLS:\n"
        "        attempts.append(attempt)\n"
        "        last_g = g\n"
        "        last_r = r\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(attempt, g, r)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': attempts,\n"
        "            'generation_result': last_g, 'verification_report': last_r,\n"
        "            'surface_report': None}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(repo_root, "provenance-tracker", log_fn + (
        "RECORD_LOG = " + repr(record_log) + "\n"
        "RAISE = " + repr(bool(tracker_raises)) + "\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    with open(RECORD_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, generation_result, verification_report, spec_bundle_hash], default=repr) + '\\n')\n"
        "    if RAISE:\n"
        "        raise RuntimeError('attempt record could not be written')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-abc123', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': generation_result, 'verification': verification_report}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    write_module(repo_root, "verifier-orchestrator", log_fn + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return " + repr(R2) + "\n"
    ))

    write_module(repo_root, "license-scanner", log_fn + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return " + repr(LICENSE_SCAN) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    write_module(repo_root, "secret-scanner", log_fn + (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_SCAN) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(dict(SECRET_SCAN, scope="precommit")) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_module(repo_root, "provenance-writer", log_fn + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n"
    ))

    return Path(general_log), Path(record_log)


def roundtrip(value):
    return json.loads(json.dumps(value, default=repr))


def read_records(record_log):
    if not record_log.exists():
        return []
    return [json.loads(line) for line in record_log.read_text().splitlines() if line.strip()]


def test_each_attempt_is_recorded_with_its_results_and_key_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    calls = [(A1, G1, None), (A2, G2, R2)]
    _, record_log = build_repo(repo_root, log_dir, calls, tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m0")

    records = read_records(record_log)
    assert len(records) == 2, records
    assert records[0] == ["comp-foo", roundtrip(G1), None, "sha256:k"]
    assert records[1] == ["comp-foo", roundtrip(G2), roundtrip(R2), "sha256:k"]


def test_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    a1 = dict(A2, number=1)
    calls = [(a1, G2, R2)]
    _, record_log = build_repo(repo_root, log_dir, calls, tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m0")

    assert field(result, "blocked") is False
    records = read_records(record_log)
    assert len(records) == 1, records