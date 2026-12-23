# hotdocs-criterion: sha256:fdf9339030c0f9626df7aba70e3b40b07e5022e3201e8f0e410b43fc76e91968
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = '''
import json
from pathlib import PurePath


def _plain(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, PurePath):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
        return _plain(v.to_dict())
    if hasattr(v, "__dict__"):
        return {k: _plain(x) for k, x in vars(v).items()
                if not k.startswith("_") and not callable(x)}
    return repr(v)


def _log(name, **data):
    with open(LOG, "a") as f:
        f.write(json.dumps({"name": name, "data": _plain(data)}) + "\\n")


def _cfg():
    with open(CFG) as f:
        return json.load(f)
'''

PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self, c):
        self.spec_bundle_hash = c["spec_bundle_hash"]
        self.spec_bundle_parts = c["spec_bundle_parts"]
        self.gate_versions = c["gate_versions"]
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:a", "versions": {"python": "3.12.4"},
                        "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=str(repo_root))
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=str(repo_root))
    return _Key(_cfg())


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=str(repo_root), spec_bundle_parts=spec_bundle_parts)
    c = _cfg()
    return {
        "hit": False,
        "reason": c["reason"],
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=str(repo_root))
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None, "source_hash": None,
            "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=str(repo_root), mode=mode)
    c = _cfg()
    return {
        "component_id": component_id,
        "spec_bundle_hash": c["spec_bundle_hash"],
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": c["spec_bundle_parts"],
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": "", "fixtures": {}}
'''

GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=str(repo_root))

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    test_author.marker = "closure-test-author"
    judge.marker = "closure-judge"
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=str(repo_root), model=model,
         mode=mode, max_attempts=max_attempts)
    return _cfg()["loop"]
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id)
    return {"attempt_id": "2026-01-01T00:00:00Z-a1b2c3", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": _plain(generation_result), "verification": _plain(verification_report)}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures")
    return []
'''

VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id, repo_root=str(repo_root),
         judge_marker=getattr(judge, "marker", None),
         test_author_marker=getattr(test_author, "marker", None))
    return _cfg()["verify_report"]
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license.scan", component_id=component_id, repo_root=str(repo_root))
    return _cfg()["license"]


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret.scan", repo_root=str(repo_root))
    return _cfg()["secret"]


def scan_files(paths, repo_root=None):
    _log("secret.scan_files")
    return _cfg()["secret"]


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


class AllowlistInvalidError(Exception):
    pass


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, inputs=inputs, repo_root=str(repo_root))
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None


def code_files(component_id, repo_root):
    return {}
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=str(repo_root))
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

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


def verification_report(overall, score):
    return {
        "component_id": "comp-foo",
        "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                      "result": "pass" if overall == "pass" else "fail"}],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": score,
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
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.8 if blocked else 0.1,
        "block_threshold": 0.7,
        "blocked": blocked,
        "matches": ([{"reference_id": "ref-1", "license_family": "gpl-3.0",
                      "risk_tier": "low", "score": 0.8}] if blocked else []),
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_result(flagged):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": ([{"rule_id": "AWS Access Key", "risk_tier": "high",
                      "file": "gen/foo/config.py", "line": 1}] if flagged else []),
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": {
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
        },
        "verification_report": verification_report("pass", 0.92),
        "surface_report": {"ok": True, "findings": []},
    }


def base_config():
    return {
        "spec_bundle_hash": "sha256:k",
        "spec_bundle_parts": {"spec": "sha256:s0", "dependency_code": "sha256:d0"},
        "gate_versions": {"verifier": "v@1"},
        "reason": "environment differs",
        "verify_report": verification_report("pass", 0.91),
        "license": license_result(False),
        "secret": secret_result(False),
        "loop": loop_result(),
    }


MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                   "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
}


def build(tmp_path, cfg):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    for slug, body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        module = slug.replace("-", "_")
        src = "LOG = " + repr(str(log)) + "\n" + "CFG = " + repr(str(cfg_path)) + "\n" + PRELUDE + body
        (d / (module + ".py")).write_text(src)
    manifest_dir = repo_root / "gen" / "foo"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / ".provenance.json").write_text(json.dumps(MANIFEST))
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def calls(entries, name):
    return [e for e in entries if e["name"] == name]


def index_of(entries, name):
    return [i for i, e in enumerate(entries) if e["name"] == name]


def test_first_scenario_reverifies_and_writes_provenance(tmp_path):
    cfg = base_config()
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    verify_calls = calls(entries, "verify")
    assert len(verify_calls) == 1
    v = verify_calls[0]["data"]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    assert v["judge_marker"] == "closure-judge"
    assert v["test_author_marker"] == "closure-test-author"

    assert calls(entries, "assemble") == []
    assert calls(entries, "run_attempts") == []
    assert calls(entries, "write_attempt_record") == []

    wp = calls(entries, "write_provenance")
    assert len(wp) == 1
    wp_index = index_of(entries, "write_provenance")[0]
    lic = index_of(entries, "license.scan")
    sec = index_of(entries, "secret.scan")
    assert lic and sec
    assert wp_index > max(lic) and wp_index > max(sec)

    inputs = wp[0]["data"]["inputs"]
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


def test_flagged_secret_scan_still_reverifies(tmp_path):
    cfg = base_config()
    cfg["secret"] = secret_result(True)
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []


def test_failed_reverification_proceeds_as_miss(tmp_path):
    cfg = base_config()
    cfg["verify_report"] = verification_report("fail", 0.91)
    cfg["license"] = license_result(True)
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    cp = index_of(entries, "check_provenance")
    assert len(cp) == 1
    watched = {"verify", "license.scan", "secret.scan", "assemble", "run_attempts",
               "write_provenance"}
    after = [e["name"] for e in entries[cp[0] + 1:] if e["name"] in watched]
    assert after == ["verify", "license.scan", "secret.scan", "assemble", "run_attempts",
                     "license.scan", "secret.scan", "write_provenance"]

    wp = calls(entries, "write_provenance")
    assert len(wp) == 1
    gen = field(wp[0]["data"]["inputs"], "generation_result")
    assert field(gen, "files") == cfg["loop"]["generation_result"]["files"]
    assert field(gen, "files") == {"foo.py": "X = 1\n"}

    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_parts(tmp_path):
    cfg = base_config()
    cfg["reason"] = "dependency code differs"
    cfg["spec_bundle_parts"] = {"spec": "s", "dependency_code": "d"}
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []
    wp = calls(entries, "write_provenance")
    assert len(wp) == 1
    assert field(wp[0]["data"]["inputs"], "spec_bundle_parts") == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    cfg = base_config()
    cfg["reason"] = "spec_bundle_hash differs"
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    assert len(calls(entries, "verify")) == 1
    assert calls(entries, "run_attempts") == []
    assert field(result, "reverified") is True


def test_assets_differ_is_not_reverified(tmp_path):
    cfg = base_config()
    cfg["reason"] = "assets differ"
    repo_root, log = build(tmp_path, cfg)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    entries = read_log(log)

    assert calls(entries, "verify") == []
    assert len(calls(entries, "run_attempts")) == 1
    assert field(result, "reverified") is False