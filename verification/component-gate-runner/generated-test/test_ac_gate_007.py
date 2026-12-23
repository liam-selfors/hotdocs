# hotdocs-criterion: sha256:16e908b1d43a1c41fa1529f41a5aaea1faa74efcf209592ec101257f8c770f5e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_KEY = {
    "owners": ["pipeline-team"],
    "source_path": "pipeline/foo/",
    "source_hash": "sha256:k",
    "verifier_version": "verifier-orchestrator@2.0.0",
}


def make_report(overall):
    second = {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"}
    if overall == "fail":
        second = {
            "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail",
            "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
            "failure_origin": "implementation",
        }
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            second,
        ],
        "requirement_results": {
            "R-FOO-001": "pass",
            "R-FOO-002": "pass" if overall == "pass" else "fail",
        },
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
    "spec_bundle_hash": "sha256:abc",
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
}

ATTEMPT = {
    "number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
    "surface_ok": True, "overall": "pass", "failed_requirements": [],
    "transcript_sha256": None, "reauthored_tests": [],
}


PRELUDE = (
    "import json\n"
    "\n"
    "def _c(v):\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if isinstance(v, dict):\n"
    "        return dict((str(k), _c(x)) for k, x in v.items())\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_c(x) for x in v]\n"
    "    if hasattr(v, '__dict__') and not callable(v):\n"
    "        return dict((k, _c(x)) for k, x in vars(v).items() if not k.startswith('_'))\n"
    "    return repr(v)\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': _c(kw)}) + '\\n')\n"
    "\n"
)


def write_fake(repo_root, slug, module, log, body):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log)) + "\n" + PRELUDE + body
    (d / (module + ".py")).write_text(src)


def build_repo(repo_root, log, sealed, verify_overall):
    checker = (
        "SEALED = " + repr(sealed) + "\n"
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        for k, v in kw.items():\n"
        "            setattr(self, k, v)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
        "    if SEALED is None:\n"
        "        return None\n"
        "    return _Obj(**SEALED)\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
        "    return _Obj(spec_bundle_hash='sha256:abc',\n"
        "                spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "                gate_versions={'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',\n"
        "                               'verifier': 'verifier-orchestrator@2.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "                               'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'},\n"
        "                assets=[], drivers=[])\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash, repo_root=str(repo_root))\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None, 'license_scan': None,\n"
        "            'secret_scan': None, 'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id, repo_root=str(repo_root))\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write_fake(repo_root, "provenance-checker", "provenance_checker", log, checker)

    assembler = (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, repo_root=str(repo_root), mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '', 'interface': '',\n"
        "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '', 'criterion_text': '',\n"
        "            'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': '', 'fixtures': {}}\n"
    )
    write_fake(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", log, assembler)

    loop = (
        "GEN = " + repr(GEN_RESULT) + "\n"
        "REPORT = " + repr(make_report("pass")) + "\n"
        "ATTEMPT = " + repr(ATTEMPT) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model=model, seed=seed, repo_root=str(repo_root))\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id, repo_root=str(repo_root), model=model)\n"
        "    on_attempt(dict(ATTEMPT), GEN, REPORT)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [dict(ATTEMPT)],\n"
        "            'generation_result': GEN, 'verification_report': REPORT,\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n"
    )
    write_fake(repo_root, "generation-loop", "generation_loop", log, loop)

    tracker = (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash, repo_root=str(repo_root))\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': _c(generation_result), 'verification': _c(verification_report)}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write_fake(repo_root, "provenance-tracker", "provenance_tracker", log, tracker)

    verifier = (
        "REPORT = " + repr(make_report(verify_overall)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@2.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id, repo_root=str(repo_root))\n"
        "    return REPORT\n"
    )
    write_fake(repo_root, "verifier-orchestrator", "verifier_orchestrator", log, verifier)

    license_src = (
        "RESULT = " + repr(LICENSE_RESULT) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id, repo_root=str(repo_root))\n"
        "    return RESULT\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    )
    write_fake(repo_root, "license-scanner", "license_scanner", log, license_src)

    secret_src = (
        "RESULT = " + repr(SECRET_RESULT) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan', repo_root=str(repo_root))\n"
        "    return RESULT\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return RESULT\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write_fake(repo_root, "secret-scanner", "secret_scanner", log, secret_src)

    writer = (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, repo_root=str(repo_root))\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id, inputs=inputs, repo_root=str(repo_root))\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )
    write_fake(repo_root, "provenance-writer", "provenance_writer", log, writer)

    reviewer = (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id, repo_root=str(repo_root))\n"
        "    return []\n"
    )
    write_fake(repo_root, "spec-reviewer", "spec_reviewer", log, reviewer)


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def names(calls):
    return [c["fn"] for c in calls]


def setup(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    build_repo(repo_root, log, sealed, overall)
    return repo_root, log


def check_sealed_inputs(call, overall):
    inputs = call["args"]["inputs"]
    assert field(inputs, "component_id") == "comp-foo"
    assert field(inputs, "owners") == ["pipeline-team"]
    assert field(inputs, "source_path") == "pipeline/foo/"
    assert field(inputs, "source_hash") == "sha256:k"
    assert field(inputs, "verifier_version") == "verifier-orchestrator@2.0.0"
    assert field(inputs, "verification_report") == make_report(overall)
    assert call["args"]["component_id"] == "comp-foo"


def test_sealed_component_pass(tmp_path):
    repo_root, log = setup(tmp_path, SEALED_KEY, "pass")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log)
    n = names(calls)

    for never in ("check_provenance", "current_provenance_key", "assemble",
                  "run_attempts", "write_attempt_record", "write_provenance"):
        assert never not in n, never

    assert n.count("verify") == 1
    assert n.count("license_scan") == 1
    assert n.count("secret_scan") == 1
    assert n.count("write_sealed_provenance") == 1

    w = n.index("write_sealed_provenance")
    assert w > n.index("verify")
    assert w > n.index("license_scan")
    assert w > n.index("secret_scan")

    check_sealed_inputs(calls[w], "pass")

    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_fail(tmp_path):
    repo_root, log = setup(tmp_path, SEALED_KEY, "fail")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log)
    n = names(calls)

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    assert n.count("write_sealed_provenance") == 1
    w = n.index("write_sealed_provenance")
    check_sealed_inputs(calls[w], "fail")
    assert field(calls[w]["args"]["inputs"], "verification_report")["overall"] == "fail"


def test_non_sealed_component_takes_generation_path(tmp_path):
    repo_root, log = setup(tmp_path, None, "pass")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log)
    n = names(calls)

    assert "write_sealed_provenance" not in n
    assert "make_closures" not in n

    expected = [
        "current_provenance_key", "check_provenance", "assemble", "run_attempts",
        "write_attempt_record", "license_scan", "secret_scan", "write_provenance",
    ]
    for name in expected:
        assert n.count(name) == 1, (name, n)
    relevant = [x for x in n if x in expected]
    assert relevant == expected

    assert field(result, "blocked") is False