# hotdocs-criterion: sha256:9f27e73bf5f49f896fb45cdc4723a5a8b4fdc0012b4a1dc7c282ce006fe9b822
import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': args}) + '\\n')\n"
)


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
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

STORED_LICENSE = dict(LICENSE_RESULT, gate_version="license_scanner@4.0.0-stored")
STORED_SECRET = dict(SECRET_RESULT, gate_version="secret_scanner@stored")

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build_fakes(repo_root, log, hit):
    header = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER

    if hit:
        check_result = {
            "hit": True,
            "reason": None,
            "verification_report": VERIFICATION_REPORT,
            "license_scan": STORED_LICENSE,
            "secret_scan": STORED_SECRET,
            "environment_changes": [],
        }
    else:
        check_result = {
            "hit": False,
            "reason": "no manifest",
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "environment_changes": [],
        }

    _write(repo_root, "provenance-checker", "provenance_checker", header + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id, str(repo_root)])\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id, str(repo_root)])\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id, spec_bundle_hash, str(repo_root)])\n"
        "    return " + repr(check_result) + "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id, str(repo_root)])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", "spec_reviewer", header + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id, str(repo_root)])\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", header + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id, str(repo_root), mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id, str(repo_root)])\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "boom"},
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    loop_result = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [
            {"number": 1, "outcome": "generation_failed", "retry_feedback": [],
             "error_category": "network", "surface_ok": None, "overall": None,
             "failed_requirements": [], "transcript_sha256": None,
             "reauthored_tests": []}
        ],
        "generation_result": generation_result,
        "verification_report": None,
        "surface_report": None,
    }
    _write(repo_root, "generation-loop", "generation_loop", header + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', [component_id, str(repo_root), model])\n"
        "    return " + repr(loop_result) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model, seed, str(repo_root)])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", "provenance_tracker", header + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id, spec_bundle_hash, str(repo_root)])\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", header + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', [component_id, str(repo_root)])\n"
        "    return " + repr(VERIFICATION_REPORT) + "\n"
    ))

    _write(repo_root, "license-scanner", "license_scanner", header + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan', [component_id, str(repo_root)])\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    ))

    _write(repo_root, "secret-scanner", "secret_scanner", header + (
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan', [str(repo_root)])\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files', [str(repo_root)])\n"
        "    return dict(" + repr(SECRET_RESULT) + ", scope='precommit')\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", "provenance_writer", header + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', [component_id, str(repo_root)])\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', [component_id, str(repo_root)])\n"
        "    return None\n"
    ))


def _read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_miss_with_generation_failed_runs_both_scanners(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fakes(repo_root, log, hit=False)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = _read_log(log)
    names = [c["call"] for c in calls]
    assert "run_attempts" in names, names

    license_calls = [c for c in calls if c["call"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["call"] == "secret_scanner.scan"]
    assert len(license_calls) == 1, names
    assert license_calls[0]["args"] == [COMPONENT_ID, str(repo_root)]
    assert len(secret_calls) == 1, names
    assert secret_calls[0]["args"] == [str(repo_root)]

    assert field(result, "provenance_hit") is False
    assert field(result, "license_scan") == LICENSE_RESULT
    assert field(result, "secret_scan") == SECRET_RESULT


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fakes(repo_root, log, hit=True)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m")

    calls = _read_log(log)
    names = [c["call"] for c in calls]
    assert "check_provenance" in names, names
    assert "license_scanner.scan" not in names, names
    assert "secret_scanner.scan" not in names, names

    assert field(result, "provenance_hit") is True