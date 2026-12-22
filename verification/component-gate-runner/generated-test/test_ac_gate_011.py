# hotdocs-criterion: sha256:21b0f91318e76ab88ba83da5986f7aaa0f072bd3ac9ce464c062528695f12bbd
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "import pathlib\n"
    "\n"
    "def _j(v):\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if isinstance(v, pathlib.PurePath):\n"
    "        return {'__path__': str(v)}\n"
    "    if isinstance(v, dict):\n"
    "        return {str(k): _j(x) for k, x in v.items()}\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_j(x) for x in v]\n"
    "    if callable(getattr(v, 'to_dict', None)):\n"
    "        return _j(v.to_dict())\n"
    "    if callable(v):\n"
    "        return {'__callable__': getattr(v, '__name__', repr(v))}\n"
    "    if hasattr(v, '__dict__'):\n"
    "        return {k: _j(x) for k, x in vars(v).items() if not k.startswith('_') and not callable(x)}\n"
    "    return repr(v)\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': _j(kw)}) + '\\n')\n"
    "\n"
    "def _cfg():\n"
    "    with open(CONFIG) as f:\n"
    "        return json.load(f)\n"
    "\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self, d):\n"
    "        self.spec_bundle_hash = d['spec_bundle_hash']\n"
    "        self.spec_bundle_parts = d['spec_bundle_parts']\n"
    "        self.gate_versions = d['gate_versions']\n"
    "        self.assets = d['assets']\n"
    "        self.drivers = d['drivers']\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
    "    c = _cfg()\n"
    "    return _Key({'spec_bundle_hash': 'sha256:k', 'spec_bundle_parts': c['parts'],\n"
    "                 'gate_versions': {'verifier': 'v@1'},\n"
    "                 'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                             'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'},\n"
    "                             'lockfile_sha256': None}],\n"
    "                 'drivers': []})\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
    "         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)\n"
    "    c = _cfg()\n"
    "    changes = ['python: pygments 2.19.2 -> 2.20.0'] if c['reason'] == 'environment differs' else []\n"
    "    return {'hit': False, 'reason': c['reason'], 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': changes}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': 's',\n"
    "            'interface': 'i', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': _cfg()['parts']}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def fake_test_author(bundle):\n"
    "    return {'model_call_error': None, 'file': None}\n"
    "\n"
    "def fake_judge(bundle):\n"
    "    return {'result': 'pass', 'rationale': None}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)\n"
    "    return (fake_test_author, fake_judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, repo_root=repo_root, model=model,\n"
    "         mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
    "    return _cfg()['loop_result']\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': _j(generation_result), 'verification': _j(verification_report)}\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, repo_root=repo_root, judge=judge, test_author=test_author)\n"
    "    return _cfg()['verify_report']\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license.scan', component_id=component_id, repo_root=repo_root)\n"
    "    return _cfg()['license']\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret.scan', repo_root=repo_root)\n"
    "    return _cfg()['secret']\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret.scan_files', paths=paths, repo_root=repo_root)\n"
    "    return _cfg()['secret']\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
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
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    raise AssertionError('check must not be called')\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    return lambda term, local_text, glossary_text: None\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

FAKES = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "provenance-tracker": PROVENANCE_TRACKER,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "spec-reviewer": SPEC_REVIEWER,
}


def verification_report(overall):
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


def license_result(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.9 if blocked else 0.1,
        "block_threshold": 0.7,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_result(flagged):
    matches = (
        [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/foo.py", "line": 1}]
        if flagged else []
    )
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def loop_generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m",
        "prompt_version": "v12",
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
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []},
        ],
        "generation_result": loop_generation_result(),
        "verification_report": verification_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


MANIFEST = {
    "spec_bundle_hash": "sha256:old",
    "spec_bundle_parts": {"spec": "sha256:oldspec", "dependency_code": "sha256:olddep"},
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                   "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "pipeline_version": "v1",
    "gate_versions": {"verifier": "v@0"},
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-2",
    "verification_report": verification_report("pass"),
    "license_scan": license_result(False),
    "secret_scan": secret_result(False),
    "assets": [],
    "drivers": [],
}


def setup_repo(tmp_path, **overrides):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    config_path = tmp_path / "config.json"
    config = {
        "reason": "environment differs",
        "parts": {"spec": "sha256:s0", "dependency_code": "sha256:d0"},
        "verify_report": verification_report("pass"),
        "license": license_result(False),
        "secret": secret_result(False),
        "loop_result": loop_result(),
    }
    config.update(overrides)
    config_path.write_text(json.dumps(config))
    for slug, body in FAKES.items():
        module_name = slug.replace("-", "_")
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = (
            "LOG = " + repr(str(log)) + "\n"
            + "CONFIG = " + repr(str(config_path)) + "\n"
            + PRELUDE
            + body
        )
        (d / (module_name + ".py")).write_text(source)
    manifest_dir = repo_root / "gen" / "foo"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / ".provenance.json").write_text(json.dumps(MANIFEST, indent=2))
    return repo_root, log, config


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def names(calls):
    return [c["fn"] for c in calls]


def calls_of(calls, fn):
    return [c for c in calls if c["fn"] == fn]


def test_environment_differs_reverifies_and_writes_provenance_from_manifest(tmp_path):
    repo_root, log, config = setup_repo(tmp_path)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_calls(log)
    fns = names(calls)

    verify_calls = calls_of(calls, "verify")
    assert len(verify_calls) == 1
    vargs = verify_calls[0]["args"]
    assert vargs["component_id"] == "comp-foo"
    assert vargs["repo_root"] == {"__path__": str(repo_root)}
    assert "make_closures" in fns
    assert vargs["judge"] == {"__callable__": "fake_judge"}
    assert vargs["test_author"] == {"__callable__": "fake_test_author"}

    assert "assemble" not in fns
    assert "run_attempts" not in fns
    assert "write_attempt_record" not in fns

    wp = calls_of(calls, "write_provenance")
    assert len(wp) == 1
    wp_index = fns.index("write_provenance")
    assert "license.scan" in fns and "secret.scan" in fns
    last_license = max(i for i, n in enumerate(fns) if n == "license.scan")
    last_secret = max(i for i, n in enumerate(fns) if n == "secret.scan")
    assert wp_index > last_license
    assert wp_index > last_secret

    wargs = wp[0]["args"]
    assert wargs["component_id"] == "comp-foo"
    inputs = wargs["inputs"]
    assert inputs["verification_report"] == config["verify_report"]
    assert inputs["license_scan_result"] == config["license"]
    assert inputs["secret_scan_result"] == config["secret"]
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == [{"number": 1, "outcome": "passed"}]
    assert inputs["provenance_hit"] is False
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    gen = inputs["generation_result"]
    assert gen["files"] == {}
    assert gen["spec_bundle_hash"] == "sha256:k"
    assert gen["model"] == "m0"
    assert gen["prompt_version"] == "v9"
    assert gen["mode"] == "agentic"
    assert gen["turns"] == 4
    assert gen["tool_calls"] == 7
    assert gen["isolation"] == "seatbelt"

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "attempts") == []
    assert field(result, "verification") == config["verify_report"]


def test_flagged_secret_scan_is_not_consulted(tmp_path):
    repo_root, log, _ = setup_repo(tmp_path, secret=secret_result(True))
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_calls(log))
    assert field(result, "reverified") is True
    assert "run_attempts" not in fns


@pytest.mark.parametrize(
    "verify_overall, license_blocked",
    [("fail", False), ("pass", True)],
    ids=["verify-fails", "license-blocked"],
)
def test_failed_reverification_proceeds_as_a_miss(tmp_path, verify_overall, license_blocked):
    repo_root, log, config = setup_repo(
        tmp_path,
        verify_report=verification_report(verify_overall),
        license=license_result(license_blocked),
    )
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_calls(log)
    fns = names(calls)
    assert "check_provenance" in fns
    after = fns[fns.index("check_provenance") + 1:]
    interesting = {"verify", "license.scan", "secret.scan", "assemble", "run_attempts", "write_provenance"}
    seq = [n for n in after if n in interesting]
    assert seq == [
        "verify", "license.scan", "secret.scan",
        "assemble", "run_attempts",
        "license.scan", "secret.scan",
        "write_provenance",
    ]
    wp = calls_of(calls, "write_provenance")
    assert len(wp) == 1
    assert wp[0]["args"]["inputs"]["generation_result"] == config["loop_result"]["generation_result"]
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_key_parts(tmp_path):
    parts = {"spec": "s", "dependency_code": "d"}
    repo_root, log, _ = setup_repo(tmp_path, reason="dependency code differs", parts=parts)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_calls(log)
    fns = names(calls)
    assert field(result, "reverified") is True
    assert "run_attempts" not in fns
    wp = calls_of(calls, "write_provenance")
    assert len(wp) == 1
    assert wp[0]["args"]["inputs"]["spec_bundle_parts"] == parts


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    repo_root, log, _ = setup_repo(tmp_path, reason="spec_bundle_hash differs")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_calls(log))
    assert fns.count("verify") == 1
    assert "run_attempts" not in fns
    assert field(result, "reverified") is True


def test_assets_differ_regenerates_without_reverifying(tmp_path):
    repo_root, log, _ = setup_repo(tmp_path, reason="assets differ")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_calls(log))
    assert "verify" not in fns
    assert fns.count("run_attempts") == 1
    assert field(result, "reverified") is False