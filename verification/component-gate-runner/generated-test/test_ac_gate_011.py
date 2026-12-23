# hotdocs-criterion: sha256:6e17aa3bcfd6306fbaa96f8ca32138eaf4a537a83630bfa9f715dc4c11764d90
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {
        "mode": "agentic",
        "generator_version": "g@1",
        "transcript_sha256": None,
        "turns": 4,
        "tool_calls": 7,
        "isolation": "seatbelt",
    },
}


def verification_report(overall, marker):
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
        "mutation_survivors": [marker],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def license_result(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/foo/foo.py", "line": 1}]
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
            {"number": 1, "outcome": "passed", "retry_feedback": [],
             "error_category": None, "surface_ok": True, "overall": "pass",
             "failed_requirements": [], "transcript_sha256": None,
             "reauthored_tests": []},
        ],
        "generation_result": loop_generation_result(),
        "verification_report": verification_report("pass", "loop-report"),
        "surface_report": {"ok": True, "findings": []},
    }


def base_config():
    return {
        "reason": "environment differs",
        "spec_bundle_parts": {"spec": "s0", "dependency_code": "d0"},
        "verify_report": verification_report("pass", "verify-report"),
        "license": license_result(False),
        "secret": secret_result(False),
        "loop_result": loop_result(),
    }


COMMON = (
    "import json\n"
    "import pathlib\n"
    "import uuid\n"
    "def _plain(v):\n"
    "    if isinstance(v, pathlib.PurePath):\n"
    "        return str(v)\n"
    "    if isinstance(v, dict):\n"
    "        return dict((str(k), _plain(x)) for k, x in v.items())\n"
    "    if isinstance(v, (list, tuple)):\n"
    "        return [_plain(x) for x in v]\n"
    "    if v is None or isinstance(v, (bool, int, float, str)):\n"
    "        return v\n"
    "    if callable(getattr(v, 'to_dict', None)):\n"
    "        return _plain(v.to_dict())\n"
    "    if hasattr(v, '__dict__') and not callable(v):\n"
    "        return dict((k, _plain(x)) for k, x in vars(v).items() if not k.startswith('_'))\n"
    "    return repr(v)\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'args': _plain(kw)}) + '\\n')\n"
)

PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:k'\n"
    "        self.spec_bundle_parts = dict(CFG['spec_bundle_parts'])\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id, repo_root=repo_root)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id, repo_root=repo_root)\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
    "         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)\n"
    "    return {'hit': False, 'reason': CFG['reason'], 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id, repo_root=repo_root)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, repo_root=repo_root, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': dict(CFG['spec_bundle_parts'])}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, repo_root=repo_root, model=model)\n"
    "    return CFG['loop_result']\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    ta_tag = 'ta-' + uuid.uuid4().hex\n"
    "    j_tag = 'j-' + uuid.uuid4().hex\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    test_author.tag = ta_tag\n"
    "    judge.tag = j_tag\n"
    "    _log('make_closures', model=model, seed=seed, repo_root=repo_root,\n"
    "         test_author=ta_tag, judge=j_tag)\n"
    "    return (test_author, judge)\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': 'a', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z',\n"
    "            'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, repo_root=repo_root,\n"
    "         judge=getattr(judge, 'tag', None), test_author=getattr(test_author, 'tag', None))\n"
    "    return CFG['verify_report']\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license.scan', component_id=component_id, repo_root=repo_root)\n"
    "    return CFG['license']\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log('secret.scan', repo_root=repo_root)\n"
    "    return CFG['secret']\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret.scan_files')\n"
    "    return CFG['secret']\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs, repo_root=repo_root)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id, repo_root=repo_root)\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

FAKES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def run_scenario(tmp_path, cfg):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    header = "LOG = " + repr(str(log)) + "\n" + "CFG = " + repr(cfg) + "\n" + COMMON
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body)
    manifest_dir = repo_root / "gen" / "foo"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / ".provenance.json").write_text(json.dumps(MANIFEST))
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    return result, entries, repo_root


def calls(entries, fn):
    return [e for e in entries if e["fn"] == fn]


def index_of(entries, fn):
    return [i for i, e in enumerate(entries) if e["fn"] == fn]


def test_scenario_1_reverify_passes_and_writes_provenance(tmp_path):
    cfg = base_config()
    result, entries, repo_root = run_scenario(tmp_path, cfg)

    verifies = calls(entries, "verify")
    assert len(verifies) == 1
    v = verifies[0]["args"]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    closures = calls(entries, "make_closures")
    assert len(closures) == 1
    assert v["judge"] == closures[0]["args"]["judge"]
    assert v["test_author"] == closures[0]["args"]["test_author"]
    assert v["judge"] is not None and v["test_author"] is not None

    assert calls(entries, "assemble") == []
    assert calls(entries, "run_attempts") == []
    assert calls(entries, "write_attempt_record") == []

    writes = index_of(entries, "write_provenance")
    assert len(writes) == 1
    lic_idx = index_of(entries, "license.scan")
    sec_idx = index_of(entries, "secret.scan")
    assert lic_idx and sec_idx
    assert writes[0] > max(lic_idx) and writes[0] > max(sec_idx)

    inputs = entries[writes[0]]["args"]["inputs"]
    assert field(inputs, "verification_report") == cfg["verify_report"]
    assert field(inputs, "license_scan_result") == cfg["license"]
    assert field(inputs, "secret_scan_result") == cfg["secret"]
    assert field(inputs, "attempts") == 2
    assert field(inputs, "attempt_history") == [{"number": 1, "outcome": "passed"}]
    assert field(inputs, "provenance_hit") is False
    assert field(inputs, "gate_versions") == {"verifier": "v@1"}
    gen = field(inputs, "generation_result")
    assert field(gen, "files") == {}
    assert field(gen, "spec_bundle_hash") == "sha256:k"
    assert field(gen, "model") == "m0"
    assert field(gen, "prompt_version") == "v9"
    assert field(gen, "mode") == "agentic"
    assert field(gen, "turns") == 4
    assert field(gen, "tool_calls") == 7
    assert field(gen, "isolation") == "seatbelt"

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "attempts") == []
    assert field(result, "verification") == cfg["verify_report"]


def test_scenario_2_secret_flagged_still_reverified(tmp_path):
    cfg = base_config()
    cfg["secret"] = secret_result(True)
    result, entries, _ = run_scenario(tmp_path, cfg)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []


def test_scenario_3_failed_reverify_proceeds_as_miss(tmp_path):
    cfg = base_config()
    cfg["verify_report"] = verification_report("fail", "verify-report")
    cfg["license"] = license_result(True)
    result, entries, _ = run_scenario(tmp_path, cfg)

    check_idx = index_of(entries, "check_provenance")
    assert len(check_idx) == 1
    relevant = {"verify", "license.scan", "secret.scan", "assemble", "run_attempts",
                "write_provenance", "write_attempt_record"}
    after = [e["fn"] for e in entries[check_idx[0] + 1:] if e["fn"] in relevant]
    assert after == [
        "verify", "license.scan", "secret.scan", "assemble", "run_attempts",
        "license.scan", "secret.scan", "write_provenance",
    ]
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    gen = field(writes[0]["args"]["inputs"], "generation_result")
    assert gen == loop_generation_result()
    assert field(result, "reverified") is False


def test_scenario_4_dependency_code_differs_reverified_with_parts(tmp_path):
    cfg = base_config()
    cfg["reason"] = "dependency code differs"
    cfg["spec_bundle_parts"] = {"spec": "s", "dependency_code": "d"}
    result, entries, _ = run_scenario(tmp_path, cfg)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    assert field(writes[0]["args"]["inputs"], "spec_bundle_parts") == {"spec": "s", "dependency_code": "d"}


def test_scenario_5_spec_bundle_hash_differs_reverified(tmp_path):
    cfg = base_config()
    cfg["reason"] = "spec_bundle_hash differs"
    result, entries, _ = run_scenario(tmp_path, cfg)
    assert len(calls(entries, "verify")) == 1
    assert calls(entries, "run_attempts") == []
    assert field(result, "reverified") is True


def test_scenario_6_assets_differ_not_reverified(tmp_path):
    cfg = base_config()
    cfg["reason"] = "assets differ"
    result, entries, _ = run_scenario(tmp_path, cfg)
    assert calls(entries, "verify") == []
    assert len(calls(entries, "run_attempts")) == 1
    assert field(result, "reverified") is False