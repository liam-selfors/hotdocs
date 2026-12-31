# hotdocs-criterion: sha256:c6134622a9276610ba8c28a51b46544e103b608b7d325a39bb99a226a9d41c2b
import copy
import json
from pathlib import Path

import component_gate_runner


COMPONENT = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def v_report(overall="pass"):
    return {
        "component_id": COMPONENT,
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
        "overall": overall,
    }


def l_scan():
    return {
        "component_id": COMPONENT,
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


def s_scan():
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


def hit_result(overall):
    return {
        "hit": True,
        "reason": None,
        "verification_report": v_report(overall),
        "license_scan": l_scan(),
        "secret_scan": s_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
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
        "generation_result": {
            "component_id": COMPONENT,
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": v_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


def spec_bundle():
    return {
        "component_id": COMPONENT,
        "spec_bundle_hash": "sha256:k",
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def prelude(log_path, module_label):
    return (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "LABEL = " + repr(module_label) + "\n"
        "def _log(fn, args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': LABEL + '.' + fn, 'args': args}, default=str) + '\\n')\n"
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def build_fakes(repo_root, log_path, overall):
    write_fake(
        repo_root,
        "provenance-checker",
        prelude(log_path, "provenance-checker")
        + "HIT = " + repr(hit_result(overall)) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:k'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash,\n"
        "         'gate_versions': gate_versions, 'repo_root': repo_root, 'spec_bundle_parts': spec_bundle_parts})\n"
        "    return copy.deepcopy(HIT)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    write_fake(
        repo_root,
        "spec-bundle-assembler",
        prelude(log_path, "spec-bundle-assembler")
        + "BUNDLE = " + repr(spec_bundle()) + "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', {'component_id': component_id, 'repo_root': repo_root, 'mode': mode})\n"
        "    return copy.deepcopy(BUNDLE)\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "         'repo_root': repo_root})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {}\n",
    )

    write_fake(
        repo_root,
        "generation-loop",
        prelude(log_path, "generation-loop")
        + "LOOP = " + repr(loop_result()) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', {'component_id': component_id, 'repo_root': repo_root, 'model': model,\n"
        "         'mode': mode, 'max_attempts': max_attempts, 'retry_feedback': retry_feedback,\n"
        "         'seed': seed, 'allow_unisolated_exec': allow_unisolated_exec})\n"
        "    return copy.deepcopy(LOOP)\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', {'model': model, 'seed': seed, 'repo_root': repo_root})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    write_fake(
        repo_root,
        "verifier-orchestrator",
        prelude(log_path, "verifier-orchestrator")
        + "REPORT = " + repr(v_report("pass")) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', {'component_id': component_id, 'repo_root': repo_root, 'mutate': mutate})\n"
        "    r = copy.deepcopy(REPORT)\n"
        "    r['component_id'] = component_id\n"
        "    return r\n",
    )

    write_fake(
        repo_root,
        "license-scanner",
        prelude(log_path, "license-scanner")
        + "RESULT = " + repr(l_scan()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('scan', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    r = copy.deepcopy(RESULT)\n"
        "    r['component_id'] = component_id\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    _log('gate_version', {'repo_root': repo_root})\n"
        "    return 'ls@1'\n",
    )

    write_fake(
        repo_root,
        "secret-scanner",
        prelude(log_path, "secret-scanner")
        + "RESULT = " + repr(s_scan()) + "\n"
        "def scan(repo_root):\n"
        "    _log('scan', {'repo_root': repo_root})\n"
        "    return copy.deepcopy(RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files', {'paths': paths, 'repo_root': repo_root})\n"
        "    r = copy.deepcopy(RESULT)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    _log('gate_version', {'repo_root': repo_root})\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    _log('propose', {'repo_root': repo_root})\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write_fake(
        repo_root,
        "provenance-writer",
        prelude(log_path, "provenance-writer")
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return {}\n",
    )

    write_fake(
        repo_root,
        "provenance-tracker",
        prelude(log_path, "provenance-tracker")
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash,\n"
        "         'repo_root': repo_root})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness', {'repo_root': repo_root})\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return []\n",
    )

    write_fake(
        repo_root,
        "spec-reviewer",
        prelude(log_path, "spec-reviewer")
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', {'targets': targets, 'repo_root': repo_root})\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('glossary_judge', {'model': model})\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', {'component_id': component_id, 'repo_root': repo_root})\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_passing_hit_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, "pass")

    result = component_gate_runner.run_component_gates(COMPONENT, repo_root, "m")

    calls = read_log(log_path)
    names = [c["fn"] for c in calls]
    checks = [i for i, n in enumerate(names) if n == "provenance-checker.check_provenance"]
    assert len(checks) == 1, names
    check_args = calls[checks[0]]["args"]
    assert check_args["spec_bundle_hash"] == "sha256:k"
    assert check_args["gate_versions"] == {"verifier": "v@1"}
    assert names[checks[0] + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == hit_result("pass")["verification_report"]


def test_hit_with_failed_report_proceeds_as_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, "fail")

    result = component_gate_runner.run_component_gates(COMPONENT, repo_root, "m")

    names = [c["fn"] for c in read_log(log_path)]
    assert names.count("generation-loop.run_attempts") == 1, names
    assert field(result, "provenance_hit") is False