# hotdocs-criterion: sha256:ef6023298ee27e71e15a0e246f1270d253c60193167775708022d79e6b8e9578
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in source (plain strings, no formatting over braces)
# ---------------------------------------------------------------------------

PRELUDE = '''
import json
import pathlib


def _j(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, dict):
        return {str(k): _j(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_j(x) for x in v]
    if hasattr(v, "__fspath__"):
        return str(v)
    if callable(v) and not isinstance(v, type) and hasattr(v, "tag"):
        return {"callable_tag": getattr(v, "tag", None)}
    if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
        return _j(v.to_dict())
    if hasattr(v, "__dataclass_fields__"):
        return {f: _j(getattr(v, f)) for f in v.__dataclass_fields__}
    if callable(v):
        return {"callable_tag": getattr(v, "tag", None)}
    if hasattr(v, "keys") and hasattr(v, "__getitem__"):
        return {str(k): _j(v[k]) for k in v.keys()}
    if hasattr(v, "__dict__"):
        return {k: _j(x) for k, x in vars(v).items() if not k.startswith("_")}
    return repr(v)


def _cfg():
    return json.loads(pathlib.Path(_CFG).read_text())


def _log(fn, **kw):
    with open(_LOG, "a") as f:
        f.write(json.dumps({"fn": fn, "kw": _j(kw)}) + "\\n")
'''

PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self, d):
        self.spec_bundle_hash = d["spec_bundle_hash"]
        self.spec_bundle_parts = d["spec_bundle_parts"]
        self.gate_versions = d["gate_versions"]
        self.assets = d["assets"]
        self.drivers = d["drivers"]


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=repo_root)
    return _Key(_cfg()["key"])


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    reason = _cfg()["reason"]
    changes = ["python: pygments 2.19.2 -> 2.20.0"] if reason == "environment differs" else []
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": changes,
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {
        "hit": False, "sealed": False, "reason": "not_sealed",
        "verification_report": None, "license_scan": None, "secret_scan": None,
        "owners": None, "source_hash": None, "written_at": None,
    }
'''

SPEC_BUNDLE_ASSEMBLER = '''

def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
    key = _cfg()["key"]
    return {
        "component_id": component_id,
        "spec_bundle_hash": key["spec_bundle_hash"],
        "spec": "spec text",
        "interface": "interface text",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": key["spec_bundle_parts"],
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "",
    }
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": ""}

    test_author.tag = "TEST-AUTHOR-MARK"
    judge.tag = "JUDGE-MARK"
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=repo_root, model=model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,
         allow_unisolated_exec=allow_unisolated_exec)
    return _cfg()["loop"]
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, generation_result=generation_result,
         verification_report=verification_report, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": _j(generation_result),
        "verification": _j(verification_report),
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):
    _log("check_readiness", repo_root=repo_root)
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id=component_id, repo_root=repo_root)
    return []
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id, repo_root=repo_root, judge=judge, test_author=test_author)
    return _cfg()["verify_report"]
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=repo_root)
    return _cfg()["license"]


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''

class AllowlistInvalidError(Exception):
    pass


def scan(repo_root):
    _log("secret_scan", repo_root=repo_root)
    return _cfg()["secret"]


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", repo_root=repo_root)
    return _cfg()["secret"]


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", repo_root=repo_root)
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

STANDINS = {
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


# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------

def make_report(overall, killed):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "mutation_score": killed / 10.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": killed,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def make_license(blocked):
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


def make_secret(flagged):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 3}]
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


LOOP_GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:k",
    "model": "m",
    "prompt_version": "v12",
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


def make_loop():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []},
        ],
        "generation_result": LOOP_GENERATION_RESULT,
        "verification_report": make_report("pass", 10),
        "surface_report": {"ok": True, "findings": []},
    }


MANIFEST_ATTEMPT_HISTORY = [{"number": 1, "outcome": "passed"}]

MANIFEST = {
    "spec_bundle_hash": "sha256:old",
    "spec_bundle_parts": {"spec": "sha256:s0", "dependency_code": "sha256:d0"},
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                   "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
    "attempts": 2,
    "attempt_history": MANIFEST_ATTEMPT_HISTORY,
    "pipeline_version": "v1",
    "gate_versions": {"verifier": "v@0"},
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-2",
    "verification_report": make_report("pass", 9),
    "license_scan": make_license(False),
    "secret_scan": make_secret(False),
    "assets": [],
    "drivers": [],
}


def base_config():
    return {
        "key": {
            "spec_bundle_hash": "sha256:k",
            "spec_bundle_parts": {"spec": "sha256:s1", "dependency_code": "sha256:d1"},
            "gate_versions": {"verifier": "v@1"},
            "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:aa", "versions": {"python": "3.12.4"},
                        "lockfile_sha256": None}],
            "drivers": [],
        },
        "reason": "environment differs",
        "verify_report": make_report("pass", 9),
        "license": make_license(False),
        "secret": make_secret(False),
        "loop": make_loop(),
    }


# ---------------------------------------------------------------------------
# Harness
# ---------------------------------------------------------------------------

def run_scenario(tmp_path, cfg):
    repo_root = tmp_path / "repo"
    ctl = tmp_path / "ctl"
    repo_root.mkdir()
    ctl.mkdir()
    log_path = ctl / "calls.log"
    cfg_path = ctl / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    log_path.write_text("")

    header = "_LOG = " + repr(str(log_path)) + "\n" + "_CFG = " + repr(str(cfg_path)) + "\n"
    for (slug, module), body in STANDINS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + PRELUDE + body)

    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True, exist_ok=True)
    (foo / ".provenance.json").write_text(json.dumps(MANIFEST, indent=2))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    return repo_root, result, calls


def names(calls):
    return [c["fn"] for c in calls]


def calls_of(calls, fn):
    return [c for c in calls if c["fn"] == fn]


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------

def test_environment_differs_passing_reverification(tmp_path):
    cfg = base_config()
    repo_root, result, calls = run_scenario(tmp_path, cfg)
    seq = names(calls)

    verifies = calls_of(calls, "verify")
    assert len(verifies) == 1
    v = verifies[0]["kw"]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    assert v["judge"] == {"callable_tag": "JUDGE-MARK"}
    assert v["test_author"] == {"callable_tag": "TEST-AUTHOR-MARK"}

    assert "assemble" not in seq
    assert "run_attempts" not in seq
    assert "write_attempt_record" not in seq

    writes = calls_of(calls, "write_provenance")
    assert len(writes) == 1
    w_idx = seq.index("write_provenance")
    assert "license_scan" in seq[:w_idx]
    assert "secret_scan" in seq[:w_idx]

    inputs = writes[0]["kw"]["inputs"]
    assert writes[0]["kw"]["component_id"] == "comp-foo"
    assert inputs["verification_report"] == cfg["verify_report"]
    assert inputs["license_scan_result"] == cfg["license"]
    assert inputs["secret_scan_result"] == cfg["secret"]
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == MANIFEST_ATTEMPT_HISTORY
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
    assert "generator_version" not in gen

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "attempts") == []
    assert field(result, "verification") == cfg["verify_report"]


def test_secret_scan_flagged_still_reverified(tmp_path):
    cfg = base_config()
    cfg["secret"] = make_secret(True)
    _, result, calls = run_scenario(tmp_path, cfg)

    assert field(result, "reverified") is True
    assert "run_attempts" not in names(calls)


@pytest.mark.parametrize(
    "overall,blocked",
    [("fail", False), ("pass", True)],
    ids=["verify-fails", "license-blocked"],
)
def test_failed_reverification_proceeds_as_miss(tmp_path, overall, blocked):
    cfg = base_config()
    cfg["verify_report"] = make_report(overall, 9)
    cfg["license"] = make_license(blocked)
    _, result, calls = run_scenario(tmp_path, cfg)
    seq = names(calls)

    after = seq[seq.index("check_provenance") + 1:]
    tracked = {"verify", "license_scan", "secret_scan", "assemble", "run_attempts", "write_provenance"}
    filtered = [n for n in after if n in tracked]
    assert filtered == [
        "verify", "license_scan", "secret_scan",
        "assemble", "run_attempts",
        "license_scan", "secret_scan",
        "write_provenance",
    ]

    writes = calls_of(calls, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["kw"]["inputs"]["generation_result"] == LOOP_GENERATION_RESULT

    assert field(result, "reverified") is False


def test_dependency_code_differs_passes_spec_bundle_parts(tmp_path):
    cfg = base_config()
    cfg["reason"] = "dependency code differs"
    cfg["key"]["spec_bundle_parts"] = {"spec": "s", "dependency_code": "d"}
    _, result, calls = run_scenario(tmp_path, cfg)

    assert field(result, "reverified") is True
    assert "run_attempts" not in names(calls)
    writes = calls_of(calls, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["kw"]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    cfg = base_config()
    cfg["reason"] = "spec_bundle_hash differs"
    _, result, calls = run_scenario(tmp_path, cfg)

    assert len(calls_of(calls, "verify")) == 1
    assert "run_attempts" not in names(calls)
    assert field(result, "reverified") is True


def test_assets_differ_does_not_reverify(tmp_path):
    cfg = base_config()
    cfg["reason"] = "assets differ"
    _, result, calls = run_scenario(tmp_path, cfg)

    assert "verify" not in names(calls)
    assert len(calls_of(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False