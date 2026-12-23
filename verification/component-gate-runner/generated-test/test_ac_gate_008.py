# hotdocs-criterion: sha256:57175d632cd6ac269ff0a285df4c5a042402862b78ac4f8c31cad9f8449bf151
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_BUNDLE_HASH = "sha256:k"

G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "truncated_response", "message": "g1 cut off"},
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
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "def run():\n    return 2\n"},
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
    "mutation_score": 0.92,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 25,
    "mutation_killed": 23,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

ATT1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "truncated_response", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

ATT2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

ATT_ONLY = {
    "number": 1, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

LICENSE = {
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

SECRET = {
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:s", "dependency_code": "sha256:d"}

LOG_HELPER = (
    "import json\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(rec, sort_keys=True, default=repr) + '\\n')\n"
)


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def write_fakes(repo_root, log, seq, tracker_raises):
    head = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER

    checker = (
        head
        + "class ProvenanceKey:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_sealed_key'})\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_provenance_key'})\n"
        + "    return ProvenanceKey()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log({'call': 'check_provenance'})\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        + "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log({'call': 'check_sealed_provenance'})\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        + "            'source_hash': None, 'written_at': None}\n"
    )
    _write(repo_root, "provenance-checker", checker)

    reviewer = (
        head
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log({'call': 'open_contradictions'})\n"
        + "    return []\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    raise AssertionError('check not expected')\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    return lambda term, local_text, glossary_text: None\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )
    _write(repo_root, "spec-reviewer", reviewer)

    assembler = (
        head
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log({'call': 'assemble'})\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        + "            'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        + "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        + "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    raise AssertionError('assemble_criterion not expected')\n"
    )
    _write(repo_root, "spec-bundle-assembler", assembler)

    loop = (
        head
        + "SEQ = " + repr(seq) + "\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log({'call': 'make_closures'})\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': ''}\n"
        + "    return (test_author, judge)\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        + "                 on_attempt=None):\n"
        + "    _log({'call': 'run_attempts', 'on_attempt_given': on_attempt is not None})\n"
        + "    attempts = []\n"
        + "    for att, gen, rep in SEQ:\n"
        + "        attempts.append(att)\n"
        + "        if on_attempt is not None:\n"
        + "            on_attempt(att, gen, rep)\n"
        + "    last = SEQ[-1]\n"
        + "    return {'passed': True, 'stop_reason': 'passed', 'attempts': attempts,\n"
        + "            'generation_result': last[1], 'verification_report': last[2],\n"
        + "            'surface_report': {'ok': True, 'findings': []}}\n"
    )
    _write(repo_root, "generation-loop", loop)

    tracker = (
        head
        + "RAISES = " + repr(tracker_raises) + "\n"
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log({'call': 'write_attempt_record', 'component_id': component_id,\n"
        + "          'generation_result': generation_result, 'verification_report': verification_report,\n"
        + "          'spec_bundle_hash': spec_bundle_hash})\n"
        + "    if RAISES:\n"
        + "        raise RuntimeError('attempt record write failed')\n"
        + "    return {'attempt_id': '2026-12-23T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        + "            'timestamp': '2026-12-23T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': generation_result, 'verification': verification_report}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        + "                    rerun_on_env_drift=False, rerun=None):\n"
        + "    raise AssertionError('check_readiness not expected')\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    return []\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )
    _write(repo_root, "provenance-tracker", tracker)

    verifier = (
        head
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log({'call': 'verify'})\n"
        + "    return " + repr(R2) + "\n"
    )
    _write(repo_root, "verifier-orchestrator", verifier)

    license_scanner = (
        head
        + "def scan(component_id, repo_root):\n"
        + "    _log({'call': 'license_scan'})\n"
        + "    return " + repr(LICENSE) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(LICENSE["gate_version"]) + "\n"
    )
    _write(repo_root, "license-scanner", license_scanner)

    secret_scanner = (
        head
        + "def scan(repo_root):\n"
        + "    _log({'call': 'secret_scan'})\n"
        + "    return " + repr(SECRET) + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    return " + repr(SECRET) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(SECRET["gate_version"]) + "\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root, "secret-scanner", secret_scanner)

    writer = (
        head
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log({'call': 'write_provenance'})\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log({'call': 'write_sealed_provenance'})\n"
        + "    return None\n"
        + "def code_files(component_id, repo_root):\n"
        + "    return {}\n"
    )
    _write(repo_root, "provenance-writer", writer)


def read_log(log):
    if not Path(log).exists():
        return []
    return [json.loads(line) for line in Path(log).read_text().splitlines() if line.strip()]


def normalize(value):
    return json.loads(json.dumps(value, sort_keys=True, default=repr))


def test_on_attempt_writes_one_record_per_attempt_with_key_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_fakes(repo_root, log, [(ATT1, G1, None), (ATT2, G2, R2)], tracker_raises=False)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = read_log(log)
    loop_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert len(loop_calls) == 1
    assert loop_calls[0]["on_attempt_given"] is True

    records = [c for c in calls if c["call"] == "write_attempt_record"]
    assert len(records) == 2, records

    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == normalize(G1)
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"

    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == normalize(G2)
    assert second["verification_report"] == normalize(R2)
    assert second["spec_bundle_hash"] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    write_fakes(repo_root, log, [(ATT_ONLY, G2, R2)], tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = read_log(log)
    records = [c for c in calls if c["call"] == "write_attempt_record"]
    assert len(records) >= 1, "write_attempt_record was never called, so its exception was not exercised"

    assert field(result, "blocked") is False