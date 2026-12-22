# hotdocs-criterion: sha256:813523fbb91239e1f3d569fd87fd7787fdb1cdf6521870c4a0d587242e510ed2
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TRACKED = ("verify", "license_scan", "secret_scan", "assemble",
           "run_attempts", "write_provenance")


def make_report(overall):
    crit = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
            "result": overall}
    if overall == "fail":
        crit["failure_detail"] = {"message": "x equals 1 failed",
                                  "expected": 1, "actual": 2}
        crit["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [crit],
        "requirement_results": {"R-FOO-001": overall},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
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
        "gate_version": "secret_scanner@4.0.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def gen_result(files):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files,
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
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True,
                      "overall": "pass", "failed_requirements": [],
                      "transcript_sha256": None, "reauthored_tests": []}],
        "generation_result": gen_result({"foo.py": "x = 1\n"}),
        "verification_report": make_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


HEADER = (
    "import json\n"
    "LOG = __LOG__\n"
    "CFG = __CFG__\n"
    "def _conv(o):\n"
    "    if hasattr(o, '__fspath__'):\n"
    "        return str(o)\n"
    "    if hasattr(o, 'to_dict') and callable(o.to_dict):\n"
    "        return o.to_dict()\n"
    "    d = getattr(o, '__dict__', None)\n"
    "    if isinstance(d, dict):\n"
    "        return {k: v for k, v in d.items() if not k.startswith('_') and not callable(v)}\n"
    "    return repr(o)\n"
    "def _log(name, **kw):\n"
    "    entry = {'name': name}\n"
    "    entry.update(kw)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, default=_conv) + '\\n')\n"
)

CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:k'\n"
    "        self.spec_bundle_parts = dict(CFG['parts'])\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash, gate_versions=gate_versions, spec_bundle_parts=spec_bundle_parts)\n"
    "    return {'hit': False, 'reason': CFG['reason'], 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': dict(CFG['parts'])}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    test_author.tag = 'TA'\n"
    "    judge.tag = 'J'\n"
    "    return (test_author, judge)\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    return CFG['loop']\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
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

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', component_id=component_id, repo_root=str(repo_root),\n"
    "         judge=getattr(judge, 'tag', None), test_author=getattr(test_author, 'tag', None))\n"
    "    return CFG['report']\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return CFG['license']\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return CFG['secret']\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return CFG['secret']\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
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

MODULES = {
    ("provenance-checker", "provenance_checker"): CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): ASSEMBLER,
    ("generation-loop", "generation_loop"): LOOP,
    ("provenance-tracker", "provenance_tracker"): TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER,
    ("license-scanner", "license_scanner"): LICENSE,
    ("secret-scanner", "secret_scanner"): SECRET,
    ("provenance-writer", "provenance_writer"): WRITER,
    ("spec-reviewer", "spec_reviewer"): REVIEWER,
}

MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {"mode": "agentic", "generator_version": "g@1",
                   "transcript_sha256": None, "turns": 4, "tool_calls": 7,
                   "isolation": "seatbelt"},
}


def setup(tmp_path, reason="environment differs", parts=None, overall="pass",
          license_blocked=False, secret_flagged=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    if parts is None:
        parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
    cfg = {
        "reason": reason,
        "parts": parts,
        "report": make_report(overall),
        "license": license_result(license_blocked),
        "secret": secret_result(secret_flagged),
        "loop": loop_result(),
    }
    header = HEADER.replace("__LOG__", repr(str(log_path))).replace("__CFG__", repr(cfg))
    for (slug, module), body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body)
    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True, exist_ok=True)
    (foo / ".provenance.json").write_text(json.dumps(MANIFEST))
    return repo_root, log_path, cfg


def read_log(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def names(calls):
    return [c["name"] for c in calls]


def test_environment_differs_reverifies_and_writes_provenance(tmp_path):
    repo_root, log_path, cfg = setup(tmp_path)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log_path)
    ns = names(calls)

    verifies = [c for c in calls if c["name"] == "verify"]
    assert len(verifies) == 1
    v = verifies[0]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    assert "make_closures" in ns
    assert ns.index("make_closures") < ns.index("verify")
    assert v["judge"] == "J"
    assert v["test_author"] == "TA"

    assert "assemble" not in ns
    assert "run_attempts" not in ns
    assert "write_attempt_record" not in ns

    writes = [i for i, n in enumerate(ns) if n == "write_provenance"]
    assert len(writes) == 1
    wi = writes[0]
    assert ns.index("license_scan") < wi
    assert ns.index("secret_scan") < wi
    assert ns.index("verify") < ns.index("license_scan")

    inputs = calls[wi]["inputs"]
    assert inputs["verification_report"] == cfg["report"]
    assert inputs["license_scan_result"] == cfg["license"]
    assert inputs["secret_scan_result"] == cfg["secret"]
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == [{"number": 1, "outcome": "passed"}]
    assert inputs["provenance_hit"] is False
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    gr = inputs["generation_result"]
    assert field(gr, "files") == {}
    assert field(gr, "spec_bundle_hash") == "sha256:k"
    assert field(gr, "model") == "m0"
    assert field(gr, "prompt_version") == "v9"
    assert field(gr, "mode") == "agentic"
    assert field(gr, "turns") == 4
    assert field(gr, "tool_calls") == 7
    assert field(gr, "isolation") == "seatbelt"

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "attempts") == []
    assert field(result, "verification") == cfg["report"]


def test_flagged_secret_scan_still_reverifies(tmp_path):
    repo_root, log_path, cfg = setup(tmp_path, secret_flagged=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    ns = names(read_log(log_path))
    assert field(result, "reverified") is True
    assert "run_attempts" not in ns


@pytest.mark.parametrize("overall,license_blocked", [("fail", False), ("pass", True)])
def test_failed_reverification_proceeds_as_miss(tmp_path, overall, license_blocked):
    repo_root, log_path, cfg = setup(tmp_path, overall=overall,
                                     license_blocked=license_blocked)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log_path)
    ns = names(calls)
    start = ns.index("check_provenance")
    after = [c for c in calls[start + 1:] if c["name"] in TRACKED]
    assert names(after) == ["verify", "license_scan", "secret_scan", "assemble",
                            "run_attempts", "license_scan", "secret_scan",
                            "write_provenance"]
    writes = [c for c in calls if c["name"] == "write_provenance"]
    assert len(writes) == 1
    gr = writes[0]["inputs"]["generation_result"]
    assert field(gr, "files") == {"foo.py": "x = 1\n"}
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_parts(tmp_path):
    parts = {"spec": "s", "dependency_code": "d"}
    repo_root, log_path, cfg = setup(tmp_path, reason="dependency code differs",
                                     parts=parts)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    calls = read_log(log_path)
    ns = names(calls)
    assert field(result, "reverified") is True
    assert "run_attempts" not in ns
    writes = [c for c in calls if c["name"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    repo_root, log_path, cfg = setup(tmp_path, reason="spec_bundle_hash differs")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    ns = names(read_log(log_path))
    assert ns.count("verify") == 1
    assert "run_attempts" not in ns
    assert field(result, "reverified") is True


def test_assets_differ_regenerates(tmp_path):
    repo_root, log_path, cfg = setup(tmp_path, reason="assets differ")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    ns = names(read_log(log_path))
    assert "verify" not in ns
    assert ns.count("run_attempts") == 1
    assert field(result, "reverified") is False