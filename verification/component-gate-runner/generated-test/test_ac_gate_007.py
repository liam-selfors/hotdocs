# hotdocs-criterion: sha256:b0f55af56883e4c2fa616113a31b36f068f46a2d7f12e75f8de301e848e2503e
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "import types\n"
    "\n"
    "def _plain(v):\n"
    "    if isinstance(v, dict):\n"
    "        return {str(k): _plain(x) for k, x in v.items()}\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_plain(x) for x in v]\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if callable(v):\n"
    "        return '<callable>'\n"
    "    if hasattr(v, 'to_dict') and callable(getattr(v, 'to_dict')):\n"
    "        return _plain(v.to_dict())\n"
    "    if hasattr(v, '__dict__'):\n"
    "        return {k: _plain(x) for k, x in vars(v).items() if not k.startswith('_')}\n"
    "    return str(v)\n"
    "\n"
    "def _log(name, **kwargs):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'fn': name, 'args': _plain(kwargs)}) + chr(10))\n"
    "\n"
)


def _hex(c):
    return "sha256:" + c * 64


def make_report(overall, sealed):
    if overall == "pass":
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "pass"}
    else:
        criteria = [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "fail",
             "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
             "failure_origin": "implementation"},
        ]
        req = {"R-FOO-001": "pass", "R-FOO-002": "fail"}
    if sealed:
        mutation = {"mutation_score": None, "mutation_error": None, "mutation_threshold": None,
                    "mutation_mutants": None, "mutation_killed": None, "mutation_survivors": []}
        assets = []
    else:
        mutation = {"mutation_score": 0.92, "mutation_error": None, "mutation_threshold": 0.8,
                    "mutation_mutants": 25, "mutation_killed": 23, "mutation_survivors": []}
        assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                   "adapter_sha256": _hex("d"), "versions": {"python": "3.12.4"},
                   "lockfile_sha256": None}]
    report = {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": req,
        "interface_drift": False,
    }
    report.update(mutation)
    report["assets"] = assets
    report["drivers"] = []
    report["overall"] = overall
    return report


LICENSE = {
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

SECRET = {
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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
    "    if not SEALED:\n"
    "        return None\n"
    "    return types.SimpleNamespace(owners=['pipeline-team'], source_path='pipeline/foo/',\n"
    "        source_hash='sha256:k', verifier_version='verifier-orchestrator@2.0.0')\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
    "    return types.SimpleNamespace(spec_bundle_hash=SPEC_HASH, spec_bundle_parts=dict(PARTS),\n"
    "        gate_versions=dict(GATE_VERSIONS), assets=[dict(PY_ASSET)], drivers=[])\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
    "        gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "        'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
    "    return {'hit': False, 'sealed': SEALED, 'reason': 'no manifest' if SEALED else 'not_sealed',\n"
    "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "        'owners': None, 'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_HASH, 'spec': 'spec',\n"
    "        'interface': 'iface', 'constraints': '', 'dependency_interfaces': {},\n"
    "        'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None, 'spec_bundle_parts': dict(PARTS)}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "        'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "        'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "    'missing_asset', 'malformed_layout')\n"
    "\n"
    "def _test_author(bundle):\n"
    "    return {'model_call_error': None, 'file': None}\n"
    "\n"
    "def _judge(bundle):\n"
    "    return {'result': 'pass', 'rationale': None}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)\n"
    "    return (_test_author, _judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "        retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, repo_root=repo_root, model=model, mode=mode,\n"
    "        max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': SPEC_HASH, 'model': model,\n"
    "        'prompt_version': 'v11', 'cache_hit': False, 'files': {'foo.py': 'x = 1'},\n"
    "        'model_call_error': None, 'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "        'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    report = REPORT\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [], 'error_category': None,\n"
    "        'surface_ok': True, 'overall': 'pass', 'failed_requirements': [],\n"
    "        'transcript_sha256': None, 'reauthored_tests': []}\n"
    "    if on_attempt is not None:\n"
    "        on_attempt(attempt, gen, report)\n"
    "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
    "        'generation_result': gen, 'verification_report': report,\n"
    "        'surface_report': {'ok': True, 'findings': []}}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id, generation_result=generation_result,\n"
    "        verification_report=verification_report, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)\n"
    "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
    "        'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': _plain(generation_result), 'verification': _plain(verification_report)}\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@2.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, repo_root=repo_root, judge=judge, test_author=test_author)\n"
    "    return REPORT\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id, repo_root=repo_root)\n"
    "    return dict(LICENSE)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return LICENSE['gate_version']\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root=repo_root)\n"
    "    return dict(SECRET)\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', paths=paths, repo_root=repo_root)\n"
    "    result = dict(SECRET)\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return SECRET['gate_version']\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs, repo_root=repo_root)\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id, inputs=inputs, repo_root=repo_root)\n"
    "    return None\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id, repo_root=repo_root)\n"
    "    return []\n"
)

MODULES = [
    ("provenance-checker", "provenance_checker", PROVENANCE_CHECKER),
    ("spec-bundle-assembler", "spec_bundle_assembler", SPEC_BUNDLE_ASSEMBLER),
    ("generation-loop", "generation_loop", GENERATION_LOOP),
    ("provenance-tracker", "provenance_tracker", PROVENANCE_TRACKER),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER_ORCHESTRATOR),
    ("license-scanner", "license_scanner", LICENSE_SCANNER),
    ("secret-scanner", "secret_scanner", SECRET_SCANNER),
    ("provenance-writer", "provenance_writer", PROVENANCE_WRITER),
    ("spec-reviewer", "spec_reviewer", SPEC_REVIEWER),
]


def make_repo(tmp_path, sealed, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    report = make_report(overall, sealed)
    header = (
        "LOG = " + repr(str(log)) + "\n"
        + "SEALED = " + repr(sealed) + "\n"
        + "REPORT = " + repr(report) + "\n"
        + "LICENSE = " + repr(LICENSE) + "\n"
        + "SECRET = " + repr(SECRET) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "SPEC_HASH = " + repr(_hex("a")) + "\n"
        + "PARTS = " + repr({"spec": _hex("b"), "dependency_code": _hex("c")}) + "\n"
        + "PY_ASSET = " + repr({"kind": "python", "path": ".", "definition_sha256": None,
                               "adapter_sha256": _hex("d"),
                               "versions": {"python": "3.12.4", "packages": _hex("e")},
                               "lockfile_sha256": None}) + "\n"
    )
    for slug, module, body in MODULES:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + PRELUDE + body, encoding="utf-8")
    return repo_root, log, report


def read_log(log):
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


SEALED_NEVER = [
    "check_provenance",
    "current_provenance_key",
    "assemble",
    "run_attempts",
    "write_attempt_record",
    "write_provenance",
]


def _assert_sealed_write(entries, report):
    names = [e["fn"] for e in entries]
    for n in SEALED_NEVER:
        assert n not in names, n + " was called for a sealed component: " + repr(names)
    assert names.count("verify") == 1, names
    assert names.count("license_scan") == 1, names
    assert names.count("secret_scan") == 1, names
    assert names.count("write_sealed_provenance") == 1, names
    w = names.index("write_sealed_provenance")
    assert w > names.index("verify"), names
    assert w > names.index("license_scan"), names
    assert w > names.index("secret_scan"), names
    args = entries[w]["args"]
    assert args["component_id"] == "comp-foo"
    inputs = args["inputs"]
    assert isinstance(inputs, dict), inputs
    assert inputs["component_id"] == "comp-foo"
    assert inputs["owners"] == ["pipeline-team"]
    assert inputs["source_path"] == "pipeline/foo/"
    assert inputs["source_hash"] == "sha256:k"
    assert inputs["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert inputs["verification_report"] == report


def test_sealed_component_passing(tmp_path):
    repo_root, log, report = make_repo(tmp_path, sealed=True, overall="pass")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)
    _assert_sealed_write(entries, report)
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False


def test_sealed_component_failing_verification(tmp_path):
    repo_root, log, report = make_repo(tmp_path, sealed=True, overall="fail")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)
    _assert_sealed_write(entries, report)
    assert report["overall"] == "fail"
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"


def test_non_sealed_component_never_writes_sealed_provenance(tmp_path):
    repo_root, log, report = make_repo(tmp_path, sealed=False, overall="pass")
    component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)
    names = [e["fn"] for e in entries]
    assert "write_sealed_provenance" not in names, names
    assert "make_closures" not in names, names
    expected = [
        "current_provenance_key",
        "check_provenance",
        "assemble",
        "run_attempts",
        "write_attempt_record",
        "license_scan",
        "secret_scan",
        "write_provenance",
    ]
    observed = [n for n in names if n in expected]
    assert observed == expected, names