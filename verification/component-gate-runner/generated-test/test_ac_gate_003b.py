# hotdocs-criterion: sha256:ee0c808e13da88a6cde7c50dd461f6834bb053de73de8bc5af8c915d6efa7353
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
)


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
                "failure_origin": "implementation",
            }
        ],
        "requirement_results": {"R-FOO-001": "fail"},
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
        "overall": "fail",
    }


def _generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-001"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _attempts():
    return [
        {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
         "error_category": None, "surface_ok": True, "overall": "fail",
         "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
         "reauthored_tests": []},
        {"number": 2, "outcome": "verification_failed", "retry_feedback": ["R-FOO-001"],
         "error_category": None, "surface_ok": True, "overall": "fail",
         "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
         "reauthored_tests": []},
        {"number": 3, "outcome": "verification_failed", "retry_feedback": ["R-FOO-001"],
         "error_category": None, "surface_ok": True, "overall": "fail",
         "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
         "reauthored_tests": []},
    ]


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _setup(repo_root, log):
    head = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER

    _write(repo_root, "provenance-checker", head + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key'})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance'})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", head + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'fn': 'open_contradictions'})\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", head + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'fn': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'fn': 'assemble_criterion'})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", head + (
        "ATTEMPTS = " + repr(_attempts()) + "\n"
        "GEN = " + repr(_generation_result()) + "\n"
        "REPORT = " + repr(_verification_report()) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log({'fn': 'run_attempts', 'retry_feedback': retry_feedback,\n"
        "          'max_attempts': max_attempts})\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': ATTEMPTS,\n"
        "            'generation_result': GEN, 'verification_report': REPORT,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'fn': 'make_closures'})\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': None})\n"
    ))

    _write(repo_root, "provenance-tracker", head + (
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log({'fn': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "license-scanner", head + (
        "def scan(component_id, repo_root):\n"
        "    _log({'fn': 'license_scan'})\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", head + (
        "def scan(repo_root):\n"
        "    _log({'fn': 'secret_scan'})\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0'\n"
    ))

    _write(repo_root, "provenance-writer", head + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_sealed_provenance'})\n"
        "    return None\n"
    ))


def _read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_gate_003b_run_attempts_called_once_and_blocked(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _setup(repo_root, log)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(run_calls) == 1, calls
    assert run_calls[0]["retry_feedback"] is None
    assert run_calls[0]["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"
    assert field(result, "attempts") == _attempts()