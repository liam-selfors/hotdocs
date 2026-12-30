# hotdocs-criterion: sha256:473457018ec830eff191452deb8c7bd7ffd9237d16e6fc5e9c746bfcd4c1597e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def v_report(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def l_result(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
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


def s_result():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def hit_result():
    return {
        "hit": True,
        "reason": None,
        "verification_report": v_report("comp-foo"),
        "license_scan": l_result("comp-foo"),
        "secret_scan": s_result(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def miss_result():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def failed_loop_result():
    return {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [
            {
                "number": 1,
                "outcome": "generation_failed",
                "retry_feedback": [],
                "error_category": "truncated_response",
                "surface_ok": None,
                "overall": None,
                "failed_requirements": [],
                "transcript_sha256": None,
                "reauthored_tests": [],
            }
        ],
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:h",
            "model": "m",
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
        },
        "verification_report": None,
        "surface_report": None,
    }


def prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': name, 'args': {k: str(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "\n"
    )


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def build_repo(repo_root, log_path, check_result, loop_result):
    repo_root.mkdir(parents=True, exist_ok=True)
    pre = prelude(log_path)

    write_module(repo_root, "provenance-checker", pre + (
        "CHECK_RESULT = " + repr(check_result) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k, default)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return json.loads(json.dumps(CHECK_RESULT))\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    ))

    write_module(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler.assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '', 'interface': '',\n"
        "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec_bundle_assembler.assemble_criterion', component_id=component_id, repo_root=repo_root)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '',\n"
        "            'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('spec_bundle_assembler.criterion_headers', component_id=component_id, repo_root=repo_root)\n"
        "    return {}\n"
    ))

    write_module(repo_root, "generation-loop", pre + (
        "LOOP_RESULT = " + repr(loop_result) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('generation_loop.run_attempts', component_id=component_id, repo_root=repo_root)\n"
        "    return json.loads(json.dumps(LOOP_RESULT))\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation_loop.make_closures', repo_root=repo_root)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_module(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker.write_attempt_record', component_id=component_id, repo_root=repo_root)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    ))

    write_module(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "V = " + repr(v_report("comp-foo")) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verifier_orchestrator.verify', component_id=component_id, repo_root=repo_root)\n"
        "    return json.loads(json.dumps(V))\n"
    ))

    write_module(repo_root, "license-scanner", pre + (
        "L = " + repr(l_result("comp-foo")) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan', component_id=component_id, repo_root=repo_root)\n"
        "    return json.loads(json.dumps(L))\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    ))

    write_module(repo_root, "secret-scanner", pre + (
        "S = " + repr(s_result()) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan', repo_root=repo_root)\n"
        "    return json.loads(json.dumps(S))\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return json.loads(json.dumps(S))\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_module(repo_root, "provenance-writer", pre + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    write_module(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec_reviewer.open_contradictions', component_id=component_id, repo_root=repo_root)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_miss_with_generation_failed_runs_both_scanners(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, miss_result(), failed_loop_result())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "generation_loop.run_attempts" in names, names

    license_calls = [c for c in calls if c["fn"] == "license_scanner.scan"]
    secret_calls = [c for c in calls if c["fn"] == "secret_scanner.scan"]
    assert len(license_calls) == 1, names
    assert len(secret_calls) == 1, names
    assert license_calls[0]["args"] == {"component_id": "comp-foo", "repo_root": str(repo_root)}
    assert secret_calls[0]["args"] == {"repo_root": str(repo_root)}

    assert field(result, "license_scan") == l_result("comp-foo")
    assert field(result, "secret_scan") == s_result()


def test_short_circuiting_hit_calls_no_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, hit_result(), failed_loop_result())

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "provenance_checker.check_provenance" in names, names
    assert "license_scanner.scan" not in names, names
    assert "secret_scanner.scan" not in names, names