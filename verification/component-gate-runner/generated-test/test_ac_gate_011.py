# hotdocs-criterion: sha256:b07bec47ba9f0a653085363610999aaa4cb88679016d743c135fe8a0c16fe68e
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
def _cfg():
    with open(_CFG, encoding="utf-8") as fh:
        return json.load(fh)


def _plain(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, pathlib.PurePath):
        return str(v)
    if isinstance(v, dict):
        return dict((str(k), _plain(x)) for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
        return _plain(v.to_dict())
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return dict((f.name, _plain(getattr(v, f.name))) for f in dataclasses.fields(v))
    if hasattr(v, "__dict__"):
        return dict((k, _plain(x)) for k, x in vars(v).items()
                    if not k.startswith("_") and not callable(x))
    return repr(v)


def _log(fn, **kw):
    entry = {"fn": fn}
    entry.update(kw)
    with open(_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_plain(entry)) + "\\n")
'''


PROVENANCE_CHECKER = '''
class _Key(object):
    def __init__(self, values):
        for name, value in values.items():
            setattr(self, name, value)


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    c = _cfg()
    _log("current_provenance_key", component_id=component_id, repo_root=repo_root)
    return _Key({
        "spec_bundle_hash": "sha256:k",
        "spec_bundle_parts": c["parts"],
        "gate_versions": {"verifier": "v@1"},
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:a", "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
    })


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    c = _cfg()
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    reason = c["reason"]
    changes = ["python: pygments 2.19.2 -> 2.20.0"] if reason == "environment differs" else []
    return {"hit": False, "reason": reason, "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": changes}


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    test_author.tag = "TEST_AUTHOR"
    judge.tag = "JUDGE"
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=repo_root, model=model)
    return _cfg()["loop"]
'''


VERIFIER = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id, repo_root=repo_root,
         judge_tag=getattr(judge, "tag", None),
         test_author_tag=getattr(test_author, "tag", None))
    return _cfg()["verify_report"]
'''


LICENSE = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=repo_root)
    return _cfg()["license"]


def gate_version(repo_root):
    return "license_scanner@4.0.3+9f2c41ab07de"
'''


SECRET = '''
class AllowlistInvalidError(Exception):
    pass


def scan(repo_root):
    _log("secret_scan", repo_root=repo_root)
    return _cfg()["secret"]


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    r = dict(_cfg()["secret"])
    r["scope"] = "precommit"
    return r


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


ASSEMBLER = '''
def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
    return {"component_id": component_id, "spec_bundle_hash": "sha256:k", "spec": "s",
            "interface": "i", "constraints": "", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None, "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"}}


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": ""}
'''


TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id)
    return {"attempt_id": "2026-01-01T00:00:00Z-a1b2c3", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": _plain(generation_result), "verification": _plain(verification_report)}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures")
    return []
'''


WRITER = '''
class MissingInputError(Exception):
    pass


class InvalidSealedInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None
'''


REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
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
    "provenance-checker": PROVENANCE_CHECKER,
    "generation-loop": GENERATION_LOOP,
    "verifier-orchestrator": VERIFIER,
    "license-scanner": LICENSE,
    "secret-scanner": SECRET,
    "spec-bundle-assembler": ASSEMBLER,
    "provenance-tracker": TRACKER,
    "provenance-writer": WRITER,
    "spec-reviewer": REVIEWER,
}


def make_report(overall):
    crit = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    if overall == "fail":
        crit = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "fail",
                "failure_detail": {"message": "x equals 1 failed", "expected": 1, "actual": 2},
                "failure_origin": "implementation"}
    return {
        "component_id": "comp-foo",
        "criteria": [crit],
        "requirement_results": {"R-FOO-001": overall},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:a", "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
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
        "matches": ([{"reference_id": "ref-1", "license_family": "gpl-3.0",
                      "risk_tier": "high", "score": 0.9}] if blocked else []),
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_secret(flagged):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": ([{"rule_id": "AWS Access Key", "risk_tier": "high",
                      "file": "gen/foo/config.py", "line": 12}] if flagged else []),
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_loop():
    gen = {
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
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": gen,
        "verification_report": make_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


MANIFEST = {
    "spec_bundle_hash": "sha256:old",
    "spec_bundle_parts": {"spec": "sha256:olds", "dependency_code": "sha256:oldd"},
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
    "verification_report": {"overall": "pass"},
    "license_scan": {"blocked": False},
    "secret_scan": {"flagged": False},
    "assets": [],
    "drivers": [],
}


def build(tmp_path, reason="environment differs", parts=None, overall="pass",
          license_blocked=False, secret_flagged=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    cfg_path = tmp_path / "cfg.json"
    if parts is None:
        parts = {"spec": "sha256:s0", "dependency_code": "sha256:d0"}
    cfg = {
        "reason": reason,
        "parts": parts,
        "verify_report": make_report(overall),
        "license": make_license(license_blocked),
        "secret": make_secret(secret_flagged),
        "loop": make_loop(),
    }
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    header = (
        "import json\n"
        "import dataclasses\n"
        "import pathlib\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_CFG = " + repr(str(cfg_path)) + "\n"
    )
    for slug, body in STANDINS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (slug.replace("-", "_") + ".py")).write_text(header + COMMON + body, encoding="utf-8")
    (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    return repo_root, log_path, cfg


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def names(entries):
    return [e["fn"] for e in entries]


def test_environment_differs_reverifies_committed_code(tmp_path):
    repo_root, log_path, cfg = build(tmp_path)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    log = read_log(log_path)
    fns = names(log)

    verifies = [e for e in log if e["fn"] == "verify"]
    assert len(verifies) == 1
    v = verifies[0]
    assert v["component_id"] == "comp-foo"
    assert v["repo_root"] == str(repo_root)
    assert v["judge_tag"] == "JUDGE"
    assert v["test_author_tag"] == "TEST_AUTHOR"
    assert "make_closures" in fns
    assert fns.index("make_closures") < fns.index("verify")

    assert "assemble" not in fns
    assert "run_attempts" not in fns
    assert "write_attempt_record" not in fns

    writes = [i for i, n in enumerate(fns) if n == "write_provenance"]
    assert len(writes) == 1
    w = writes[0]
    lic = [i for i, n in enumerate(fns) if n == "license_scan"]
    sec = [i for i, n in enumerate(fns) if n == "secret_scan"]
    assert lic and sec
    assert max(lic) < w and max(sec) < w
    assert fns.index("verify") < min(lic)

    inputs = log[w]["inputs"]
    assert inputs["verification_report"] == cfg["verify_report"]
    assert inputs["license_scan_result"] == cfg["license"]
    assert inputs["secret_scan_result"] == cfg["secret"]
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
    assert field(result, "verification") == cfg["verify_report"]


def test_flagged_secret_scan_still_reverifies(tmp_path):
    repo_root, log_path, cfg = build(tmp_path, secret_flagged=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_log(log_path))
    assert field(result, "reverified") is True
    assert "run_attempts" not in fns


@pytest.mark.parametrize("overall,license_blocked", [
    ("fail", False),
    ("pass", True),
    ("fail", True),
])
def test_failed_reverification_proceeds_as_miss(tmp_path, overall, license_blocked):
    repo_root, log_path, cfg = build(tmp_path, overall=overall, license_blocked=license_blocked)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    log = read_log(log_path)
    fns = names(log)
    assert "check_provenance" in fns
    start = fns.index("check_provenance") + 1
    tracked = {"verify", "license_scan", "secret_scan", "assemble", "run_attempts", "write_provenance"}
    after = [n for n in fns[start:] if n in tracked]
    assert after == ["verify", "license_scan", "secret_scan", "assemble", "run_attempts",
                     "license_scan", "secret_scan", "write_provenance"]
    writes = [e for e in log if e["fn"] == "write_provenance"]
    assert len(writes) == 1
    gen = writes[0]["inputs"]["generation_result"]
    assert gen == cfg["loop"]["generation_result"]
    assert gen["files"] == {"foo.py": "X = 1\n"}
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_key_parts(tmp_path):
    parts = {"spec": "s", "dependency_code": "d"}
    repo_root, log_path, cfg = build(tmp_path, reason="dependency code differs", parts=parts)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    log = read_log(log_path)
    fns = names(log)
    assert field(result, "reverified") is True
    assert "run_attempts" not in fns
    writes = [e for e in log if e["fn"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    repo_root, log_path, cfg = build(tmp_path, reason="spec_bundle_hash differs")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_log(log_path))
    assert fns.count("verify") == 1
    assert "run_attempts" not in fns
    assert field(result, "reverified") is True


def test_assets_differ_goes_straight_to_generation(tmp_path):
    repo_root, log_path, cfg = build(tmp_path, reason="assets differ")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    fns = names(read_log(log_path))
    assert "verify" not in fns
    assert fns.count("run_attempts") == 1
    assert field(result, "reverified") is False