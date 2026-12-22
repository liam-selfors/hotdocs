# hotdocs-criterion: sha256:4b0e7c308bf7c9513778562e234d2bdc4162ec7617ded113b0377609b14a92f9
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "\n"
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'name': name, 'args': kw}, default=repr) + '\\n')\n"
    "\n"
    "def _f(v, n):\n"
    "    return v[n] if isinstance(v, dict) else getattr(v, n)\n"
    "\n"
    "class _Obj:\n"
    "    def __init__(self, **kw):\n"
    "        self.__dict__.update(kw)\n"
    "\n"
)


def make_report(overall):
    if overall == "pass":
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "pass"}
    else:
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "implementation",
                "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
            },
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "fail"}
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": req,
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
        "overall": overall,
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

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:a",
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


def write_module(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def write_fakes(repo_root, log, sealed, overall):
    head = "LOG = " + repr(str(log)) + "\n" + PRELUDE
    report = make_report(overall)

    write_module(repo_root, "provenance-checker", head
        + "SEALED = " + repr(sealed) + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', component_id=component_id)\n"
        + "    if SEALED:\n"
        + "        return _Obj(owners=['pipeline-team'], source_path='pipeline/foo/', source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')\n"
        + "    return None\n"
        + "\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', component_id=component_id)\n"
        + "    return _Obj(spec_bundle_hash='sha256:a', spec_bundle_parts={'spec': 'sha256:b', 'dependency_code': 'sha256:c'},\n"
        + "                gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0', 'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus', 'secret_scanner': 'secret_scanner@4.0.0', 'generator': 'generator@3.0.0+v1'},\n"
        + "                assets=[], drivers=[])\n"
        + "\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', component_id=component_id)\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None, 'license_scan': None, 'secret_scan': None, 'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', component_id=component_id)\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None, 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    write_module(repo_root, "spec-bundle-assembler", head
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble', component_id=component_id, mode=mode)\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:a', 'spec': '', 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:b', 'dependency_code': 'sha256:c'}}\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion', component_id=component_id)\n"
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    )

    write_module(repo_root, "generation-loop", head
        + "GEN_RESULT = " + repr(GEN_RESULT) + "\n"
        + "REPORT = " + repr(make_report("pass")) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        + "\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures', model=model, seed=seed)\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n"
        + "\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        + "    _log('run_attempts', component_id=component_id)\n"
        + "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [], 'error_category': None, 'surface_ok': True, 'overall': 'pass', 'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}\n"
        + "    if on_attempt is not None:\n"
        + "        on_attempt(attempt, GEN_RESULT, REPORT)\n"
        + "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt], 'generation_result': GEN_RESULT, 'verification_report': REPORT, 'surface_report': {'ok': True, 'findings': []}}\n"
    )

    write_module(repo_root, "provenance-tracker", head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record', component_id=component_id)\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
        + "\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        + "    _log('check_readiness')\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        + "\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log('last_requirement_failures')\n"
        + "    return []\n"
    )

    write_module(repo_root, "verifier-orchestrator", head
        + "REPORT = " + repr(report) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify', component_id=component_id)\n"
        + "    return REPORT\n"
    )

    write_module(repo_root, "license-scanner", head
        + "RESULT = " + repr(LICENSE_RESULT) + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan', component_id=component_id)\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return RESULT['gate_version']\n"
    )

    write_module(repo_root, "secret-scanner", head
        + "RESULT = " + repr(SECRET_RESULT) + "\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan')\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log('secret_scan_files')\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return RESULT['gate_version']\n"
        + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        + "    pass\n"
        + "\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )

    write_module(repo_root, "provenance-writer", head
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "\n"
        + "class MissingInputError(Exception):\n"
        + "    pass\n"
        + "\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance', component_id=component_id)\n"
        + "    return None\n"
        + "\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance', component_id=component_id,\n"
        + "         inputs_component_id=_f(inputs, 'component_id'),\n"
        + "         owners=list(_f(inputs, 'owners')),\n"
        + "         source_path=_f(inputs, 'source_path'),\n"
        + "         source_hash=_f(inputs, 'source_hash'),\n"
        + "         verifier_version=_f(inputs, 'verifier_version'),\n"
        + "         verification_report=_f(inputs, 'verification_report'))\n"
        + "    return None\n"
        + "\n"
        + "def code_files(component_id, repo_root):\n"
        + "    return {}\n"
    )

    write_module(repo_root, "spec-reviewer", head
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions', component_id=component_id)\n"
        + "    return []\n"
        + "\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log('check')\n"
        + "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        + "\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    def judge(term, local_text, glossary_text):\n"
        + "        return None\n"
        + "    return judge\n"
        + "\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )
    return report


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def names_of(entries):
    return [e["name"] for e in entries]


def setup(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    report = write_fakes(repo_root, log, sealed, overall)
    return repo_root, log, report


def test_sealed_component_skips_generation_and_writes_sealed_provenance(tmp_path):
    repo_root, log, report = setup(tmp_path, True, "pass")
    assert not (repo_root / "specs" / "components" / "foo" / "component.md").exists()

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log)
    names = names_of(entries)
    for never in ["check_provenance", "current_provenance_key", "assemble",
                  "run_attempts", "write_attempt_record", "write_provenance"]:
        assert names.count(never) == 0, (never, names)
    for once in ["verify", "license_scan", "secret_scan"]:
        assert names.count(once) == 1, (once, names)
    assert names.count("write_sealed_provenance") == 1, names

    w = names.index("write_sealed_provenance")
    assert w > names.index("verify")
    assert w > names.index("license_scan")
    assert w > names.index("secret_scan")

    args = entries[w]["args"]
    assert args["component_id"] == "comp-foo"
    assert args["inputs_component_id"] == "comp-foo"
    assert args["owners"] == ["pipeline-team"]
    assert args["source_path"] == "pipeline/foo/"
    assert args["source_hash"] == "sha256:k"
    assert args["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert args["verification_report"] == report

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verification_is_blocked_and_still_written(tmp_path):
    repo_root, log, report = setup(tmp_path, True, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    entries = read_log(log)
    names = names_of(entries)
    assert names.count("write_sealed_provenance") == 1, names
    args = entries[names.index("write_sealed_provenance")]["args"]
    assert args["verification_report"] == report
    assert args["verification_report"]["overall"] == "fail"


def test_non_sealed_component_never_calls_sealed_steps(tmp_path):
    repo_root, log, _ = setup(tmp_path, False, "pass")

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = names_of(read_log(log))
    assert "write_sealed_provenance" not in names, names
    assert "make_closures" not in names, names

    expected = ["current_provenance_key", "check_provenance", "assemble",
                "run_attempts", "write_attempt_record", "license_scan",
                "secret_scan", "write_provenance"]
    filtered = [n for n in names if n in expected]
    assert filtered == expected, names