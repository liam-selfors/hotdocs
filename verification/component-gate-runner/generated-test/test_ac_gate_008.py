# hotdocs-criterion: sha256:1d908103c4a0a0ba676aa99a67e187f5336a6fa506a6d101eb46be2160a6fbb4
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


G1 = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "network", "message": "g1-marker"},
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
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 2  # g2-marker\n"},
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
    "mutation_survivors": ["r2-marker"],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

A1 = {
    "number": 1, "outcome": "generation_failed", "retry_feedback": [],
    "error_category": "network", "surface_ok": None, "overall": None,
    "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
}

A2 = {
    "number": 2, "outcome": "passed", "retry_feedback": [],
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

SURFACE = {"ok": True, "findings": []}


def log_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
    )


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def build_fakes(repo_root, log_path, on_attempt_calls, tracker_raises):
    pre = log_prelude(log_path)

    checker = pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:k") + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key'})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )
    write_module(repo_root, "provenance-checker", checker)

    reviewer = pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    raise AssertionError('check not expected')\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )
    write_module(repo_root, "spec-reviewer", reviewer)

    assembler = pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise AssertionError('assemble_criterion not expected')\n"
    )
    write_module(repo_root, "spec-bundle-assembler", assembler)

    calls_src = ""
    for (a, g, r) in on_attempt_calls:
        calls_src += "    on_attempt(" + repr(a) + ", " + repr(g) + ", " + repr(r) + ")\n"
    last_attempts = [c[0] for c in on_attempt_calls]
    last_g = on_attempt_calls[-1][1]
    last_r = on_attempt_calls[-1][2]
    loop = pre + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
        "    return (lambda bundle: None, lambda bundle: None)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts'})\n"
        + calls_src +
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': " + repr(last_attempts) + ",\n"
        "            'generation_result': " + repr(last_g) + ",\n"
        "            'verification_report': " + repr(last_r) + ",\n"
        "            'surface_report': " + repr(SURFACE) + "}\n"
    )
    write_module(repo_root, "generation-loop", loop)

    if tracker_raises:
        body = (
            "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
            "    raise RuntimeError('tracker exploded')\n"
        )
    else:
        body = (
            "    _log({'call': 'write_attempt_record', 'component_id': component_id,\n"
            "          'generation_result': generation_result,\n"
            "          'verification_report': verification_report,\n"
            "          'spec_bundle_hash': spec_bundle_hash})\n"
            "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
            "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
            "            'generation': generation_result, 'verification': verification_report}\n"
        )
    tracker = pre + (
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        + body +
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    raise AssertionError('check_readiness not expected')\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write_module(repo_root, "provenance-tracker", tracker)

    verifier = pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify'})\n"
        "    return " + repr(R2) + "\n"
    )
    write_module(repo_root, "verifier-orchestrator", verifier)

    license_src = pre + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n"
    )
    write_module(repo_root, "license-scanner", license_src)

    secret_src = pre + (
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write_module(repo_root, "secret-scanner", secret_src)

    writer = pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
    )
    write_module(repo_root, "provenance-writer", writer)


def read_log(log_path):
    p = Path(log_path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def test_write_attempt_record_called_once_per_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, [(A1, G1, None), (A2, G2, R2)], tracker_raises=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    assert field(result, "blocked") is False

    records = [e for e in read_log(log_path) if e["call"] == "write_attempt_record"]
    assert len(records) == 2

    first, second = records
    assert first["component_id"] == "comp-foo"
    assert first["generation_result"] == G1
    assert first["verification_report"] is None
    assert first["spec_bundle_hash"] == "sha256:k"

    assert second["component_id"] == "comp-foo"
    assert second["generation_result"] == G2
    assert second["verification_report"] == R2
    assert second["spec_bundle_hash"] == "sha256:k"


def test_write_attempt_record_exception_does_not_change_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, [(A2, G2, R2)], tracker_raises=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    records = [e for e in read_log(log_path) if e["call"] == "write_attempt_record"]
    assert len(records) == 1
    assert field(result, "blocked") is False