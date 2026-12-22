# hotdocs-criterion: sha256:59d628f71299c8058a75a00f69fd26f84fc77f0589127147f9ef2ca83d80e15c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _report(overall):
    if overall == "pass":
        criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        score = 0.9
        mutants = 10
        killed = 9
        threshold = 0.8
        survivors = ["foo.py:1: a < b -> a >= b"]
    else:
        criterion = {
            "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
        }
        score = 0.9
        mutants = 10
        killed = 9
        threshold = 0.8
        survivors = []
    return {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": overall},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": score,
        "mutation_error": None,
        "mutation_threshold": threshold,
        "mutation_mutants": mutants,
        "mutation_killed": killed,
        "mutation_survivors": survivors,
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _license(blocked):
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


def _secret(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 12}]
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


def _loop_result():
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m",
        "prompt_version": "v9",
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
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []}
        ],
        "generation_result": generation_result,
        "verification_report": _report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


PRELUDE_TEMPLATE_HEAD = (
    "import json\n"
    "LOG = "
)


def _prelude(log_path, config_path):
    return (
        "import json\n"
        "import copy\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CONFIG = " + repr(str(config_path)) + "\n"
        "def _cfg():\n"
        "    with open(CONFIG) as f:\n"
        "        return json.load(f)\n"
        "def _log(name, **kw):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'call': name, 'args': kw}, default=repr, sort_keys=True) + '\\n')\n"
    )


PROVENANCE_CHECKER = (
    "class ProvenanceKey:\n"
    "    def __init__(self, **kw):\n"
    "        self.__dict__.update(kw)\n"
    "    def __getitem__(self, k):\n"
    "        return self.__dict__[k]\n"
    "    def get(self, k, d=None):\n"
    "        return self.__dict__.get(k, d)\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    c = _cfg()\n"
    "    return ProvenanceKey(\n"
    "        spec_bundle_hash='sha256:k',\n"
    "        spec_bundle_parts=dict(c['parts']),\n"
    "        gate_versions={'verifier': 'v@1'},\n"
    "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                 'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'},\n"
    "                 'lockfile_sha256': None}],\n"
    "        drivers=[],\n"
    "    )\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
    "         gate_versions=gate_versions, repo_root=str(repo_root), spec_bundle_parts=spec_bundle_parts)\n"
    "    c = _cfg()\n"
    "    changes = []\n"
    "    if c['reason'] == 'environment differs':\n"
    "        changes = ['python: pygments 2.19.2 -> 2.20.0']\n"
    "    return {'hit': False, 'reason': c['reason'], 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': changes}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id, repo_root=str(repo_root))\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, repo_root=str(repo_root), mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': 's',\n"
    "            'interface': 'i', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id, repo_root=str(repo_root))\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=str(repo_root))\n"
    "    def fake_test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def fake_judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (fake_test_author, fake_judge)\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, repo_root=str(repo_root), model=model,\n"
    "         mode=mode, max_attempts=max_attempts)\n"
    "    return copy.deepcopy(_cfg()['loop'])\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, repo_root=str(repo_root),\n"
    "         judge=getattr(judge, '__name__', None), test_author=getattr(test_author, '__name__', None))\n"
    "    return copy.deepcopy(_cfg()['verify_report'])\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id, repo_root=str(repo_root))\n"
    "    return copy.deepcopy(_cfg()['license'])\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
)

SECRET = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', repo_root=str(repo_root))\n"
    "    return copy.deepcopy(_cfg()['secret'])\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return copy.deepcopy(_cfg()['secret'])\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, repo_root=str(repo_root),\n"
    "         inputs_is_dict=isinstance(inputs, dict), inputs=dict(inputs))\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id, repo_root=str(repo_root))\n"
    "    return {'attempt_id': '2026-10-25T14:32:01Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-10-25T14:32:01Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id, repo_root=str(repo_root))\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

STANDINS = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER,
    ("license-scanner", "license_scanner"): LICENSE,
    ("secret-scanner", "secret_scanner"): SECRET,
    ("provenance-writer", "provenance_writer"): WRITER,
    ("provenance-tracker", "provenance_tracker"): TRACKER,
    ("spec-reviewer", "spec_reviewer"): REVIEWER,
}


def _setup(tmp_path, reason="environment differs", parts=None, overall="pass",
           license_blocked=False, secret_flagged=False, loop=None):
    if parts is None:
        parts = {"spec": "sha256:s0", "dependency_code": "sha256:d0"}
    if loop is None:
        loop = _loop_result()
    ctl = tmp_path / "ctl"
    ctl.mkdir()
    log_path = ctl / "calls.log"
    log_path.write_text("")
    config_path = ctl / "config.json"
    config = {
        "reason": reason,
        "parts": parts,
        "verify_report": _report(overall),
        "license": _license(license_blocked),
        "secret": _secret(secret_flagged),
        "loop": loop,
    }
    config_path.write_text(json.dumps(config))

    repo_root = tmp_path / "repo"
    prelude = _prelude(log_path, config_path)
    for (slug, module), body in STANDINS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(prelude + body)

    (repo_root / "specs" / "components" / "foo" / "acceptance").mkdir(parents=True, exist_ok=True)
    (repo_root / "verification" / "foo" / "generated-test").mkdir(parents=True, exist_ok=True)

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                       "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True, exist_ok=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest))
    return repo_root, log_path, config


def _calls(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _names(calls):
    return [c["call"] for c in calls]


def _run(repo_root, log_path):
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    return result, _calls(log_path)


def test_first_scenario_reverifies_and_writes_provenance(tmp_path):
    repo_root, log_path, config = _setup(tmp_path)
    result, calls = _run(repo_root, log_path)
    names = _names(calls)

    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert len(verify_calls) == 1
    v = verify_calls[0]["args"]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    assert v["judge"] == "fake_judge"
    assert v["test_author"] == "fake_test_author"
    assert "make_closures" in names
    assert names.index("make_closures") < names.index("verify")

    assert "assemble" not in names
    assert "run_attempts" not in names
    assert "write_attempt_record" not in names

    writes = [i for i, n in enumerate(names) if n == "write_provenance"]
    assert len(writes) == 1
    w_idx = writes[0]
    assert "license_scan" in names and "secret_scan" in names
    assert w_idx > max(i for i, n in enumerate(names) if n == "license_scan")
    assert w_idx > max(i for i, n in enumerate(names) if n == "secret_scan")

    w = calls[w_idx]["args"]
    assert w["component_id"] == "comp-foo"
    assert w["repo_root"] == str(repo_root)
    assert w["inputs_is_dict"] is True
    inputs = w["inputs"]
    assert inputs["verification_report"] == config["verify_report"]
    assert inputs["license_scan_result"] == config["license"]
    assert inputs["secret_scan_result"] == config["secret"]
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == [{"number": 1, "outcome": "passed"}]
    assert inputs["provenance_hit"] is False
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    gr = inputs["generation_result"]
    assert gr["files"] == {}
    assert gr["spec_bundle_hash"] == "sha256:k"
    assert gr["model"] == "m0"
    assert gr["prompt_version"] == "v9"
    assert gr["mode"] == "agentic"
    assert gr["turns"] == 4
    assert gr["tool_calls"] == 7
    assert gr["isolation"] == "seatbelt"
    assert "generator_version" not in gr

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "attempts") == []
    assert field(result, "verification") == config["verify_report"]


def test_secret_flag_does_not_stop_reverification(tmp_path):
    repo_root, log_path, _ = _setup(tmp_path, secret_flagged=True)
    result, calls = _run(repo_root, log_path)
    assert field(result, "reverified") is True
    assert "run_attempts" not in _names(calls)


def test_failed_reverification_proceeds_as_miss(tmp_path):
    loop = _loop_result()
    repo_root, log_path, _ = _setup(tmp_path, overall="fail", license_blocked=True, loop=loop)
    result, calls = _run(repo_root, log_path)
    names = _names(calls)
    assert "check_provenance" in names
    after = names[names.index("check_provenance") + 1:]
    tracked = {"verify", "license_scan", "secret_scan", "assemble", "run_attempts", "write_provenance"}
    seq = [n for n in after if n in tracked]
    assert seq == [
        "verify", "license_scan", "secret_scan", "assemble", "run_attempts",
        "license_scan", "secret_scan", "write_provenance",
    ]
    writes = [c for c in calls if c["call"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["args"]["inputs"]["generation_result"] == loop["generation_result"]
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_parts(tmp_path):
    parts = {"spec": "s", "dependency_code": "d"}
    repo_root, log_path, _ = _setup(tmp_path, reason="dependency code differs", parts=parts)
    result, calls = _run(repo_root, log_path)
    assert field(result, "reverified") is True
    assert "run_attempts" not in _names(calls)
    writes = [c for c in calls if c["call"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["args"]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    repo_root, log_path, _ = _setup(tmp_path, reason="spec_bundle_hash differs")
    result, calls = _run(repo_root, log_path)
    names = _names(calls)
    assert names.count("verify") == 1
    assert "run_attempts" not in names
    assert field(result, "reverified") is True


def test_assets_differ_regenerates_without_reverification(tmp_path):
    repo_root, log_path, _ = _setup(tmp_path, reason="assets differ")
    result, calls = _run(repo_root, log_path)
    names = _names(calls)
    assert "verify" not in names
    assert names.count("run_attempts") == 1
    assert field(result, "reverified") is False