# hotdocs-criterion: sha256:887aaf587d73f35ffc3c5fb623bd969d5ed827f40a9d6614d14ac558f63710e9
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
import json


def _log(fn, **kw):
    with open(LOG, "a") as f:
        f.write(json.dumps({"fn": fn, "args": kw}, default=str) + "\\n")


def _report(overall):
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


def _license(tag):
    return {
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
        "tag": tag,
    }


def _secret(tag):
    return {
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
        "tag": tag,
    }
'''

PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:k"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@1"}
        self.assets = []
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=repo_root)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    return {
        "hit": True,
        "reason": None,
        "verification_report": _report(OVERALL),
        "license_scan": _license("hit"),
        "secret_scan": _secret("hit"),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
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

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:k",
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id, repo_root=repo_root)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "",
    }
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=repo_root, model=model,
         mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [],
             "error_category": None, "surface_ok": True, "overall": "pass",
             "failed_requirements": [], "transcript_sha256": None,
             "reauthored_tests": []},
        ],
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:k",
            "model": model,
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         repo_root=repo_root)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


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
    _log("verify", component_id=component_id, repo_root=repo_root)
    return _report("pass")
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=repo_root)
    return _license("fresh")


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan", repo_root=repo_root)
    return _secret("fresh")


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", repo_root=repo_root)
    return _secret("precommit")


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    _log("propose", repo_root=repo_root)
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id=component_id, repo_root=repo_root)
    return {}
'''

SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", repo_root=repo_root)
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [],
            "degraded": False}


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


def _setup(tmp_path, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    header = "LOG = " + repr(str(log)) + "\n" + "OVERALL = " + repr(overall) + "\n"
    for (slug, module), body in FAKES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + COMMON + body)
    return repo_root, log


def _calls(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _expected_report(overall):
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


def test_passing_hit_short_circuits(tmp_path):
    repo_root, log = _setup(tmp_path, "pass")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    names = [c["fn"] for c in calls]
    assert "check_provenance" in names, names
    idx = names.index("check_provenance")
    cp = calls[idx]["args"]
    assert cp["spec_bundle_hash"] == "sha256:k"
    assert cp["gate_versions"] == {"verifier": "v@1"}
    assert "current_provenance_key" in names[:idx]
    assert names[idx + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == _expected_report("pass")


def test_failed_hit_proceeds_as_miss(tmp_path):
    repo_root, log = _setup(tmp_path, "fail")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c["fn"] for c in _calls(log)]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False