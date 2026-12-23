# hotdocs-criterion: sha256:828c1bcb8521022573c8f91cd9226eb47aeb0377a61b8613c6c5800e952c14fa
"""AC-GATE-011: re-verifying committed code on a provenance miss (R-GATE-011)."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
import json
from pathlib import PurePath


def _j(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, PurePath):
        return str(v)
    if isinstance(v, dict):
        return dict((str(k), _j(x)) for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return [_j(x) for x in v]
    if callable(v):
        return {"callable": getattr(v, "__name__", repr(v))}
    if hasattr(v, "__dict__"):
        return dict((k, _j(x)) for k, x in vars(v).items() if not k.startswith("_"))
    return repr(v)


def _log(fn, **args):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"fn": fn, "args": _j(args)}) + "\\n")


def _cfg():
    with open(CFG, encoding="utf-8") as fh:
        return json.load(fh)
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
    c = _cfg()
    return _Key({
        "spec_bundle_hash": "sha256:k",
        "spec_bundle_parts": c["spec_bundle_parts"],
        "gate_versions": {"verifier": "v@1"},
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:0", "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
    })


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    c = _cfg()
    reason = c["reason"]
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": ["python: pygments 2.19.2 -> 2.20.0"] if reason == "environment differs" else [],
        "environment_error": None,
        "code_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:k",
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:a", "dependency_code": "sha256:b"},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": "", "fixtures": {}}
'''

GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def fake_test_author_closure(bundle):
    return {"model_call_error": None, "file": None}


def fake_judge_closure(bundle):
    return {"result": "pass", "rationale": None}


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root, llm_backend=llm_backend)
    return (fake_test_author_closure, fake_judge_closure)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, bundle=bundle, repo_root=repo_root,
         model=model, mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
         seed=seed, llm_backend=llm_backend, allow_unisolated_exec=allow_unisolated_exec,
         on_attempt=on_attempt)
    return _cfg()["loop"]
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, generation_result=generation_result,
         verification_report=verification_report, spec_bundle_hash=spec_bundle_hash, repo_root=repo_root)
    return {"attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": _j(generation_result), "verification": _j(verification_report)}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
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
    _log("secret_scan_files", paths=paths, repo_root=repo_root)
    s = _cfg()["secret"]
    s["scope"] = "precommit"
    return s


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


def code_files(component_id, repo_root):
    return {}
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", targets=targets)
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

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


def verify_report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
                      "result": "pass" if overall == "pass" else "fail"}],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:0", "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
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
        "matches": [{"reference_id": "ref-1", "license_family": "gpl-3.0",
                     "risk_tier": "low", "score": 0.9}] if blocked else [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_result(flagged):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": [{"rule_id": "AWS Access Key", "risk_tier": "high",
                     "file": "gen/foo/config.py", "line": 12}] if flagged else [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


LOOP_GENERATION = {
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
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": dict(LOOP_GENERATION),
        "verification_report": verify_report("pass"),
        "surface_report": {"ok": True, "findings": []},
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


def setup(tmp_path, reason="environment differs", overall="pass", license_blocked=False,
          secret_flagged=False, parts=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.jsonl"
    log.write_text("", encoding="utf-8")
    cfg_path = tmp_path / "cfg.json"
    cfg = {
        "reason": reason,
        "spec_bundle_parts": parts if parts is not None else {"spec": "sha256:a", "dependency_code": "sha256:b"},
        "verify_report": verify_report(overall),
        "license": license_result(license_blocked),
        "secret": secret_result(secret_flagged),
        "loop": loop_result(),
    }
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    header = "LOG = " + repr(str(log)) + "\nCFG = " + repr(str(cfg_path)) + "\n"
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + COMMON + body, encoding="utf-8")
    manifest_dir = repo_root / "gen" / "foo"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / ".provenance.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    return repo_root, log, cfg


def read_log(log):
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls(entries, name):
    return [e for e in entries if e["fn"] == name]


def run(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, "m")


def test_environment_differs_reverifies_and_writes_from_manifest(tmp_path):
    repo_root, log, cfg = setup(tmp_path)
    result = run(repo_root)
    entries = read_log(log)

    verifies = calls(entries, "verify")
    assert len(verifies) == 1
    va = verifies[0]["args"]
    assert va["component_id"] == "comp-foo"
    assert va["repo_root"] == str(repo_root)
    assert va["judge"] == {"callable": "fake_judge_closure"}
    assert va["test_author"] == {"callable": "fake_test_author_closure"}
    assert len(calls(entries, "make_closures")) >= 1

    assert calls(entries, "assemble") == []
    assert calls(entries, "run_attempts") == []
    assert calls(entries, "write_attempt_record") == []

    names = [e["fn"] for e in entries]
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    w_index = names.index("write_provenance")
    assert "license_scan" in names[:w_index]
    assert "secret_scan" in names[:w_index]

    inputs = writes[0]["args"]["inputs"]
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
    repo_root, log, cfg = setup(tmp_path, secret_flagged=True)
    result = run(repo_root)
    entries = read_log(log)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []


def test_failed_reverification_proceeds_as_a_miss(tmp_path):
    repo_root, log, cfg = setup(tmp_path, overall="fail", license_blocked=True)
    result = run(repo_root)
    entries = read_log(log)
    names = [e["fn"] for e in entries]
    start = names.index("check_provenance")
    wanted = {"verify", "license_scan", "secret_scan", "assemble", "run_attempts", "write_provenance"}
    sequence = [n for n in names[start + 1:] if n in wanted]
    assert sequence == [
        "verify", "license_scan", "secret_scan", "assemble", "run_attempts",
        "license_scan", "secret_scan", "write_provenance",
    ]
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    gen = writes[0]["args"]["inputs"]["generation_result"]
    assert gen == LOOP_GENERATION
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_spec_bundle_parts(tmp_path):
    parts = {"spec": "s", "dependency_code": "d"}
    repo_root, log, cfg = setup(tmp_path, reason="dependency code differs", parts=parts)
    result = run(repo_root)
    entries = read_log(log)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["args"]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    repo_root, log, cfg = setup(tmp_path, reason="spec_bundle_hash differs")
    result = run(repo_root)
    entries = read_log(log)
    assert len(calls(entries, "verify")) == 1
    assert calls(entries, "run_attempts") == []
    assert field(result, "reverified") is True


def test_assets_differ_is_not_reverified(tmp_path):
    repo_root, log, cfg = setup(tmp_path, reason="assets differ")
    result = run(repo_root)
    entries = read_log(log)
    assert calls(entries, "verify") == []
    assert len(calls(entries, "run_attempts")) == 1
    assert field(result, "reverified") is False