# hotdocs-criterion: sha256:eedb7b289585c064ddcc8017308f54fa3ccde2713de45b488d0e2d374079a717
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _vr(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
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
        "overall": overall,
    }


def _lic(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _sec():
    return {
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


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'kw': kw}, default=str, sort_keys=True) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _build_repo(tmp_path, hit_vr, hit_lic, hit_sec, loop_vr, loop_lic, loop_sec):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "specs" / "components" / "foo" / "acceptance").mkdir(parents=True)
    log_path = tmp_path / "calls.log"
    h = _header(log_path)

    _write(repo_root, "provenance-checker", h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
        "         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)\n"
        "    return {'hit': True, 'reason': None,\n"
        "            'verification_report': " + repr(hit_vr) + ",\n"
        "            'license_scan': " + repr(hit_lic) + ",\n"
        "            'secret_scan': " + repr(hit_sec) + ",\n"
        "            'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    ))

    _write(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id, repo_root=repo_root)\n"
        "    return []\n"
    ))

    _write(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': 'spec',\n"
        "            'interface': 'iface', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    ))

    gen_result = {
        "component_id": "comp-foo", "spec_bundle_hash": "sha256:k", "model": "m",
        "prompt_version": "v1", "cache_hit": False, "files": {"foo.py": "X = 1\n"},
        "model_call_error": None, "refused": None, "retry_feedback": None, "mode": "single",
        "transcript_sha256": None, "turns": 1, "tool_calls": 0, "isolation": None,
    }
    attempt = {
        "number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
        "surface_ok": True, "overall": "pass", "failed_requirements": [],
        "transcript_sha256": None, "reauthored_tests": [],
    }
    _write(repo_root, "generation-loop", h + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, repo_root=repo_root, model=model,\n"
        "         mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [" + repr(attempt) + "],\n"
        "            'generation_result': " + repr(gen_result) + ",\n"
        "            'verification_report': " + repr(loop_vr) + ",\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed, repo_root=repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
        "         repo_root=repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    ))

    _write(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id, repo_root=repo_root)\n"
        "    return " + repr(loop_vr) + "\n"
    ))

    _write(repo_root, "license-scanner", h + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id, repo_root=repo_root)\n"
        "    return " + repr(loop_lic) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    ))

    _write(repo_root, "secret-scanner", h + (
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root=repo_root)\n"
        "    return " + repr(loop_sec) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    ))

    _write(repo_root, "provenance-writer", h + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
    ))

    return repo_root, log_path


def test_passing_hit_short_circuits(tmp_path):
    hit_vr = _vr("pass")
    hit_lic = _lic(False)
    hit_sec = _sec()
    repo_root, log_path = _build_repo(
        tmp_path, hit_vr, hit_lic, hit_sec, _vr("pass"), _lic(False), _sec())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "check_provenance" in names, names
    idx = names.index("check_provenance")
    cp = calls[idx]["kw"]
    assert cp["spec_bundle_hash"] == "sha256:k"
    assert cp["gate_versions"] == {"verifier": "v@1"}
    assert names[idx + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == hit_vr


def test_failing_hit_proceeds_as_miss(tmp_path):
    repo_root, log_path = _build_repo(
        tmp_path, _vr("fail"), _lic(False), _sec(), _vr("pass"), _lic(False), _sec())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False