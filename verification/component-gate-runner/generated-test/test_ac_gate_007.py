# hotdocs-criterion: sha256:cfd9842e808d8b2df1eedb35d8f0176d060f55940ed290d2c902b56fb3a65624
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _report(overall):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
    ]
    if overall == "pass":
        criteria.append(
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"}
        )
        requirement_results = {"R-FOO-001": "pass", "R-FOO-002": "pass"}
    else:
        criteria.append(
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
                "failure_origin": "implementation",
            }
        )
        requirement_results = {"R-FOO-001": "pass", "R-FOO-002": "fail"}
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": requirement_results,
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


def _common(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry, default=str) + '\\n')\n"
        "def _f(v, n):\n"
        "    return v.get(n) if isinstance(v, dict) else getattr(v, n, None)\n"
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _setup(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    common = _common(log)
    report = _report(overall)

    _write(repo_root, "provenance-checker", common + (
        "SEALED = " + repr(sealed) + "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    if not SEALED:\n"
        "        return None\n"
        "    return _Obj(owners=['pipeline-team'], source_path='pipeline/foo/',\n"
        "                source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return _Obj(spec_bundle_hash='sha256:h',\n"
        "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "                gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
        "                indirect_code={}, testing_hash='sha256:e')\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no_manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", common + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': 's',\n"
        "            'interface': 'i', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log({'call': 'criterion_headers', 'component_id': component_id})\n"
        "    return {}\n"
    ))

    _write(repo_root, "generation-loop", common + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "REPORT = " + repr(_report("pass")) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id})\n"
        "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
        "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1\\n'},\n"
        "           'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "           'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "           'isolation': None}\n"
        "    if on_attempt is not None:\n"
        "        on_attempt(attempt, gen, REPORT)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
        "            'generation_result': gen, 'verification_report': REPORT,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
    ))

    _write(repo_root, "provenance-tracker", common + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log({'call': 'last_requirement_failures'})\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log({'call': 'check_readiness'})\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    ))

    _write(repo_root, "verifier-orchestrator", common + (
        "GATE_VERSION = 'verifier-orchestrator@2.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(report) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log({'call': 'verify', 'component_id': component_id})\n"
        "    return REPORT\n"
    ))

    _write(repo_root, "license-scanner", common + (
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
    ))

    _write(repo_root, "secret-scanner", common + (
        "def _result():\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return _result()\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log({'call': 'secret_scan_files'})\n"
        "    return _result()\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", common + (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id,\n"
        "          'inputs_component_id': _f(inputs, 'component_id'),\n"
        "          'owners': _f(inputs, 'owners'), 'source_path': _f(inputs, 'source_path'),\n"
        "          'source_hash': _f(inputs, 'source_hash'),\n"
        "          'verifier_version': _f(inputs, 'verifier_version'),\n"
        "          'verification_report': _f(inputs, 'verification_report')})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", common + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "            'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))
    return repo_root, log, report


def _calls(log):
    return [json.loads(line) for line in Path(log).read_text(encoding="utf-8").splitlines() if line.strip()]


def _names(calls):
    return [c["call"] for c in calls]


def test_sealed_component_passing(tmp_path):
    repo_root, log, report = _setup(tmp_path, sealed=True, overall="pass")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = _calls(log)
    names = _names(calls)

    for never in ("check_provenance", "current_provenance_key", "assemble", "run_attempts",
                  "write_attempt_record", "write_provenance"):
        assert names.count(never) == 0, (never, names)
    assert names.count("verify") == 1, names
    assert names.count("license_scan") == 1, names
    assert names.count("secret_scan") == 1, names
    assert names.count("write_sealed_provenance") == 1, names

    w = names.index("write_sealed_provenance")
    assert w > names.index("verify")
    assert w > names.index("license_scan")
    assert w > names.index("secret_scan")

    entry = calls[w]
    assert entry["component_id"] == "comp-foo"
    assert entry["inputs_component_id"] == "comp-foo"
    assert entry["owners"] == ["pipeline-team"]
    assert entry["source_path"] == "pipeline/foo/"
    assert entry["source_hash"] == "sha256:k"
    assert entry["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert entry["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verification(tmp_path):
    repo_root, log, report = _setup(tmp_path, sealed=True, overall="fail")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = _calls(log)
    names = _names(calls)

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"
    assert names.count("write_sealed_provenance") == 1, names
    entry = calls[names.index("write_sealed_provenance")]
    assert entry["verification_report"] == report
    assert entry["verification_report"]["overall"] == "fail"


def test_non_sealed_component_takes_generation_path(tmp_path):
    repo_root, log, _ = _setup(tmp_path, sealed=False, overall="pass")
    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    names = _names(_calls(log))

    assert "write_sealed_provenance" not in names, names
    assert "make_closures" not in names, names
    expected = ["current_provenance_key", "check_provenance", "assemble", "run_attempts",
                "write_attempt_record", "license_scan", "secret_scan", "write_provenance"]
    filtered = [n for n in names if n in expected]
    assert filtered == expected, names