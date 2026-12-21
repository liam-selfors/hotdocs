# hotdocs-criterion: sha256:58cfaa1ea5e72404486d7e55f4c8a525fa689de9aad997d3c8d6ffd8602a973c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_BUNDLE_PARTS = {"spec": "sha256:s", "dependency_code": "sha256:d"}

PYTHON_ASSET = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:a",
    "versions": {"python": "3.12.4"},
    "lockfile_sha256": None,
}


def verification_report(overall, marker):
    result = "pass" if overall == "pass" else "fail"
    criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": result}
    if result == "fail":
        criterion["failure_detail"] = {"message": "x equals 1 failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": result},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [marker],
        "assets": [dict(PYTHON_ASSET)],
        "drivers": [],
        "overall": overall,
    }


def license_scan(marker, blocked=False):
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
        "marker": marker,
    }


def secret_scan(marker):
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
        "marker": marker,
    }


def generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "X = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "surface_ok": True,
                "overall": "pass",
                "failed_requirements": [],
                "transcript_sha256": None,
                "reauthored_tests": [],
            }
        ],
        "generation_result": generation_result(),
        "verification_report": verification_report("pass", "loop-verification"),
        "surface_report": {"ok": True, "findings": []},
    }


def header(log_path):
    return (
        "import json\n"
        + "LOG = " + repr(str(log_path)) + "\n"
        + "def _log(fn, **kw):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        + "        f.write(json.dumps({'fn': fn, 'args': kw}, default=str) + '\\n')\n"
        + "\n"
    )


def write_module(repo_root, slug, log_path, body):
    directory = repo_root / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (slug.replace("-", "_") + ".py")
    path.write_text(header(log_path) + body, encoding="utf-8")


def build_repo(repo_root, log_path, check_result, run_result):
    write_module(
        repo_root, "provenance-checker", log_path,
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.assets = [" + repr(PYTHON_ASSET) + "]\n"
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
        "    return " + repr(check_result) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )
    write_module(
        repo_root, "spec-bundle-assembler", log_path,
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': 'S',\n"
        "            'interface': 'I', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )
    write_module(
        repo_root, "generation-loop", log_path,
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, repo_root=repo_root, model=model, mode=mode,\n"
        "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
        "    return " + repr(run_result) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed, repo_root=repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )
    write_module(
        repo_root, "provenance-tracker", log_path,
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness', repo_root=repo_root)\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', component_id=component_id, repo_root=repo_root)\n"
        "    return []\n",
    )
    write_module(
        repo_root, "verifier-orchestrator", log_path,
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id, repo_root=repo_root)\n"
        "    return " + repr(verification_report("pass", "verify")) + "\n",
    )
    write_module(
        repo_root, "license-scanner", log_path,
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id, repo_root=repo_root)\n"
        "    return " + repr(license_scan("fresh-license")) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', repo_root=repo_root)\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )
    write_module(
        repo_root, "secret-scanner", log_path,
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root=repo_root)\n"
        "    return " + repr(secret_scan("fresh-secret")) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', repo_root=repo_root)\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n",
    )
    write_module(
        repo_root, "provenance-writer", log_path,
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n",
    )
    write_module(
        repo_root, "spec-reviewer", log_path,
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id, repo_root=repo_root)\n"
        "    return []\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def hit_result(overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report(overall, "hit-verification"),
        "license_scan": license_scan("hit-license", blocked=False),
        "secret_scan": secret_scan("hit-secret"),
        "environment_changes": [],
    }


def test_passing_hit_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    check_result = hit_result("pass")
    build_repo(repo_root, log_path, check_result, loop_result())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "check_provenance" in names, names
    assert names.count("check_provenance") == 1, names

    cp = calls[names.index("check_provenance")]
    assert cp["args"]["spec_bundle_hash"] == "sha256:k"
    assert cp["args"]["gate_versions"] == {"verifier": "v@1"}

    assert names.index("current_provenance_key") < names.index("check_provenance"), names
    after = names[names.index("check_provenance") + 1:]
    assert after == [], after

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == check_result["verification_report"]


def test_hit_with_failed_report_proceeds_as_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, hit_result("fail"), loop_result())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c["fn"] for c in read_log(log_path)]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False