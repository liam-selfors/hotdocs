# hotdocs-criterion: sha256:cc8cdf1fd0756c6ea1c61fbfb0fae5237547691ed80d207e4cd55f3cca633f80
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"
KEY_HASH = "sha256:k"

G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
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
    "spec_bundle_hash": "sha256:k",
    "model": "m-test",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "def f():\n    return 2\n"},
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
    "mutation_score": 0.95,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 20,
    "mutation_killed": 19,
    "mutation_survivors": ["foo.py:2: 2 -> 3"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

ATTEMPT_1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "truncated_response", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

ATTEMPT_2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
    "error_category": None, "surface_ok": True, "overall": "pass",
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
)


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def build_repo(tmp_path, raise_in_tracker):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log_line = "LOG = " + repr(str(log)) + "\n"

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n---\n\n# Foo\n"
    )

    # provenance-checker
    _write(repo_root, "provenance-checker",
        log_line + LOG_HELPER
        + "import types\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_sealed_key'})\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_provenance_key'})\n"
        + "    return types.SimpleNamespace(spec_bundle_hash=" + repr(KEY_HASH)
        + ", spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS)
        + ", gate_versions=" + repr(GATE_VERSIONS)
        + ", assets=[], drivers=[])\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log({'call': 'check_provenance'})\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,"
        + " 'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log({'call': 'check_sealed_provenance'})\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,"
        + " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    # spec-reviewer
    _write(repo_root, "spec-reviewer",
        log_line + LOG_HELPER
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

    # spec-bundle-assembler
    bundle = {
        "component_id": COMPONENT_ID, "spec_bundle_hash": KEY_HASH, "spec": "s",
        "interface": "i", "constraints": "", "dependency_interfaces": {},
        "dependency_context": {}, "dependency_usage": {}, "vars": {},
        "glossary": "", "hint_code": None, "spec_bundle_parts": SPEC_BUNDLE_PARTS,
    }
    _write(repo_root, "spec-bundle-assembler",
        log_line + LOG_HELPER
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log({'call': 'assemble'})\n"
        + "    return " + repr(bundle) + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    raise AssertionError('assemble_criterion not expected')\n"
    )

    # generation-loop
    _write(repo_root, "generation-loop",
        log_line + LOG_HELPER
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        + " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log({'call': 'make_closures'})\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': ''}\n"
        + "    return (test_author, judge)\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        + " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        + "    g1 = " + repr(G1) + "\n"
        + "    g2 = " + repr(G2) + "\n"
        + "    r2 = " + repr(R2) + "\n"
        + "    a1 = " + repr(ATTEMPT_1) + "\n"
        + "    a2 = " + repr(ATTEMPT_2) + "\n"
        + "    _log({'call': 'run_attempts', 'g1': id(g1), 'g2': id(g2), 'r2': id(r2)})\n"
        + "    if on_attempt is not None:\n"
        + "        on_attempt(a1, g1, None)\n"
        + "        on_attempt(a2, g2, r2)\n"
        + "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [a1, a2],"
        + " 'generation_result': g2, 'verification_report': r2, 'surface_report': None}\n"
    )

    # provenance-tracker
    _write(repo_root, "provenance-tracker",
        log_line + LOG_HELPER
        + "RAISE = " + repr(bool(raise_in_tracker)) + "\n"
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log({'call': 'write_attempt_record', 'component_id': component_id,"
        + " 'gen_id': id(generation_result), 'gen': generation_result,"
        + " 'report_is_none': verification_report is None,"
        + " 'report_id': None if verification_report is None else id(verification_report),"
        + " 'report': verification_report, 'spec_bundle_hash': spec_bundle_hash})\n"
        + "    if RAISE:\n"
        + "        raise RuntimeError('attempt record write failed')\n"
        + "    return {'attempt_id': '2026-12-10T00:00:00Z-abc123', 'component_id': component_id,"
        + " 'timestamp': '2026-12-10T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        + " 'generation': generation_result, 'verification': verification_report}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        + "    raise AssertionError('check_readiness not expected')\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    return []\n"
    )

    # verifier-orchestrator
    _write(repo_root, "verifier-orchestrator",
        log_line + LOG_HELPER
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log({'call': 'verify'})\n"
        + "    return " + repr(R2) + "\n"
    )

    # license-scanner
    _write(repo_root, "license-scanner",
        log_line + LOG_HELPER
        + "def scan(component_id, repo_root):\n"
        + "    _log({'call': 'license_scan'})\n"
        + "    return " + repr(LICENSE_RESULT) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    )

    # secret-scanner
    _write(repo_root, "secret-scanner",
        log_line + LOG_HELPER
        + "def scan(repo_root):\n"
        + "    _log({'call': 'secret_scan'})\n"
        + "    return " + repr(SECRET_RESULT) + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
    )

    # provenance-writer
    _write(repo_root, "provenance-writer",
        log_line + LOG_HELPER
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "class MissingInputError(Exception):\n"
        + "    pass\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log({'call': 'write_provenance'})\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log({'call': 'write_sealed_provenance'})\n"
        + "    return None\n"
    )

    return repo_root, log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_write_attempt_record_called_once_per_attempt(tmp_path):
    repo_root, log = build_repo(tmp_path, raise_in_tracker=False)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = read_log(log)
    loop_calls = [e for e in entries if e["call"] == "run_attempts"]
    assert len(loop_calls) == 1
    loop = loop_calls[0]

    records = [e for e in entries if e["call"] == "write_attempt_record"]
    assert len(records) == 2

    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["gen"] == G1
    assert first["gen_id"] == loop["g1"]
    assert first["report_is_none"] is True
    assert first["report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"

    assert second["component_id"] == "comp-foo"
    assert second["gen"] == G2
    assert second["gen_id"] == loop["g2"]
    assert second["report_is_none"] is False
    assert second["report"] == R2
    assert second["report_id"] == loop["r2"]
    assert second["spec_bundle_hash"] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root, log = build_repo(tmp_path, raise_in_tracker=True)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    records = [e for e in read_log(log) if e["call"] == "write_attempt_record"]
    assert len(records) >= 1
    assert field(result, "blocked") is False