# hotdocs-criterion: sha256:a5a2a063ca35861afadd278473e46fcfe354806fd15447bdf255b843494f9093
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(overall):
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


def _license_scan(blocked):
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


def _secret_scan():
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
        + "LOG = " + repr(str(log_path)) + "\n"
        + "def _log(name, args):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        + "        f.write(json.dumps({'call': name, 'args': args}, default=repr) + '\\n')\n"
        + "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _setup(repo_root, log_path, hit_overall, hit_vr, hit_ls, hit_ss, loop_result):
    h = _header(log_path)

    checker = (
        h
        + "VR = " + repr(hit_vr) + "\n"
        + "LS = " + repr(hit_ls) + "\n"
        + "SS = " + repr(hit_ss) + "\n"
        + "class _Key:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = 'sha256:k'\n"
        + "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        + "        self.gate_versions = {'verifier': 'v@1'}\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', {'component_id': component_id, 'repo_root': str(repo_root)})\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', {'component_id': component_id, 'repo_root': str(repo_root)})\n"
        + "    return _Key()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash,\n"
        + "         'gate_versions': gate_versions, 'repo_root': str(repo_root), 'spec_bundle_parts': spec_bundle_parts})\n"
        + "    return {'hit': True, 'reason': None, 'verification_report': VR, 'license_scan': LS,\n"
        + "            'secret_scan': SS, 'environment_changes': [], 'environment_error': None,\n"
        + "            'code_changes': [], 'notes': []}\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', {'component_id': component_id})\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        + "            'written_at': None}\n"
    )
    _write(repo_root, "provenance-checker", checker)

    assembler = (
        h
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble', {'component_id': component_id, 'mode': mode})\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        + "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        + "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        + "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id})\n"
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        + "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        + "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    )
    _write(repo_root, "spec-bundle-assembler", assembler)

    loop = (
        h
        + "RESULT = " + repr(loop_result) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        + "                 on_attempt=None):\n"
        + "    _log('run_attempts', {'component_id': component_id, 'model': model, 'mode': mode,\n"
        + "         'max_attempts': max_attempts})\n"
        + "    return RESULT\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures', {'model': model, 'seed': seed})\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': ''}\n"
        + "    return (test_author, judge)\n"
    )
    _write(repo_root, "generation-loop", loop)

    tracker = (
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash})\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        + "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': {}, 'verification': None}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        + "                    rerun_on_env_drift=False, rerun=None):\n"
        + "    _log('check_readiness', {})\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        + "            'secret_scan': None, 'not_ready_reasons': []}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log('last_requirement_failures', {'component_id': component_id})\n"
        + "    return []\n"
    )
    _write(repo_root, "provenance-tracker", tracker)

    verifier = (
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "VR = " + repr(_verification_report("pass")) + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify', {'component_id': component_id})\n"
        + "    return dict(VR)\n"
    )
    _write(repo_root, "verifier-orchestrator", verifier)

    license_scanner = (
        h
        + "LS = " + repr(_license_scan(False)) + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan', {'component_id': component_id})\n"
        + "    return dict(LS)\n"
        + "def gate_version(repo_root):\n"
        + "    _log('license_gate_version', {})\n"
        + "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    _write(repo_root, "license-scanner", license_scanner)

    secret_scanner = (
        h
        + "SS = " + repr(_secret_scan()) + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        + "    pass\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan', {})\n"
        + "    return dict(SS)\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log('secret_scan_files', {})\n"
        + "    d = dict(SS)\n"
        + "    d['scope'] = 'precommit'\n"
        + "    return d\n"
        + "def gate_version(repo_root):\n"
        + "    _log('secret_gate_version', {})\n"
        + "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        + "def propose(repo_root):\n"
        + "    _log('propose', {})\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root, "secret-scanner", secret_scanner)

    writer = (
        h
        + "class MissingInputError(Exception):\n"
        + "    pass\n"
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance', {'component_id': component_id})\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance', {'component_id': component_id})\n"
        + "    return None\n"
        + "def code_files(component_id, repo_root):\n"
        + "    _log('code_files', {'component_id': component_id})\n"
        + "    return {}\n"
    )
    _write(repo_root, "provenance-writer", writer)

    reviewer = (
        h
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions', {'component_id': component_id})\n"
        + "    return []\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log('check', {})\n"
        + "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        + "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    _log('glossary_judge', {})\n"
        + "    def judge(term, local_text, glossary_text):\n"
        + "        return None\n"
        + "    return judge\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )
    _write(repo_root, "spec-reviewer", reviewer)


def _calls(log_path):
    if not Path(log_path).exists():
        return []
    out = []
    for line in Path(log_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []},
        ],
        "generation_result": {
            "component_id": "comp-foo", "spec_bundle_hash": "sha256:k", "model": "m",
            "prompt_version": "v1", "cache_hit": False, "files": {"foo.py": "x = 1\n"},
            "model_call_error": None, "refused": None, "retry_feedback": None, "mode": "single",
            "transcript_sha256": None, "turns": 1, "tool_calls": 0, "isolation": None,
        },
        "verification_report": _verification_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


def test_passing_hit_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    hit_vr = _verification_report("pass")
    _setup(repo_root, log_path, "pass", hit_vr, _license_scan(False), _secret_scan(), _loop_result())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    names = [c["call"] for c in calls]
    assert "check_provenance" in names, names
    cp = [c for c in calls if c["call"] == "check_provenance"]
    assert len(cp) == 1
    assert cp[0]["args"]["spec_bundle_hash"] == "sha256:k"
    assert cp[0]["args"]["gate_versions"] == {"verifier": "v@1"}
    idx = names.index("check_provenance")
    assert names[idx + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == hit_vr


def test_failing_hit_proceeds_as_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    hit_vr = _verification_report("fail")
    _setup(repo_root, log_path, "fail", hit_vr, _license_scan(False), _secret_scan(), _loop_result())

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c["call"] for c in _calls(log_path)]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False