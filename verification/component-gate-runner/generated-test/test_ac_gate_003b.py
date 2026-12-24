# hotdocs-criterion: sha256:a13d43156d97821996ef9fca12c5a7967f4a18b948bfbd974199d86eef88cfdb
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kw):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': name, 'args': kw}, default=str) + '\\n')\n"
        "\n"
    )


_REPORT_SRC = '''
def _report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "fail" if overall == "fail" else "pass",
             "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
             "failure_origin": "implementation"} if overall == "fail" else
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "fail" if overall == "fail" else "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }
'''


PROVENANCE_CHECKER = '''
class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:abc"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:a", "versions": {"python": "3.12.0"},
                        "lockfile_sha256": None}]
        self.drivers = []

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id)
    return None

def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id)
    return _Key()

def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }

def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id)
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass

def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, mode=mode)
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:abc",
        "spec": "spec",
        "interface": "iface",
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
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": "", "fixtures": {}}
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")

def _attempt(number, feedback):
    return {"number": number, "outcome": "verification_failed", "retry_feedback": feedback,
            "error_category": None, "surface_ok": True, "overall": "fail",
            "failed_requirements": ["R-FOO-001"], "transcript_sha256": None,
            "reauthored_tests": []}

def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, model=model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)
    gen = {
        "component_id": component_id, "spec_bundle_hash": "sha256:abc", "model": model,
        "prompt_version": "v11", "cache_hit": False, "files": {"foo.py": "x = 1\\n"},
        "model_call_error": None, "refused": None, "retry_feedback": ["R-FOO-001"],
        "mode": "single", "transcript_sha256": None, "turns": 1, "tool_calls": 0,
        "isolation": None,
    }
    return {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [_attempt(1, []), _attempt(2, ["R-FOO-001"]), _attempt(3, ["R-FOO-001"])],
        "generation_result": gen,
        "verification_report": _report("fail"),
        "surface_report": {"ok": True, "findings": []},
    }

def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed)
    def test_author(bundle):
        return {"model_call_error": None, "file": None}
    def judge(bundle):
        return {"result": "pass", "rationale": None}
    return (test_author, judge)
'''

PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id)
    return {"attempt_id": "2026-01-01T00:00:00Z-a", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}

def last_requirement_failures(component_id, repo_root):
    return []
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id=component_id)
    return _report("pass")
'''

LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id)
    return {"component_id": component_id,
            "gate_version": "license_scanner@4.0.0-no-reference-corpus",
            "evaluated": False, "reason": "no-reference-corpus", "similarity_score": None,
            "block_threshold": None, "blocked": False, "matches": [], "notified": False,
            "notification_delivery_error": None, "cache_hit": False}

def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''
def _result(scope):
    return {"scope": scope, "gate_version": "secret_scanner@4.0.0", "flagged": False,
            "matches": [], "allowed": [], "digests": [], "unused_allowlist_entries": [],
            "notified": False, "notification_delivery_error": None, "cache_hit": False}

def scan(repo_root):
    _log("secret_scan")
    return _result("full")

def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _result("precommit")

def gate_version(repo_root):
    return "secret_scanner@4.0.0"

def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id)
    return None

def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None

def code_files(component_id, repo_root):
    _log("code_files", component_id=component_id)
    return {}
'''

SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id)
    return []

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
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


def _write_fake(repo_root, slug, body, log_path, with_report=False):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = _header(log_path)
    if with_report:
        src = src + _REPORT_SRC + "\n"
    src = src + body
    (d / (module + ".py")).write_text(src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_ac_gate_003b_run_attempts_called_once_and_blocked(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    _write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    _write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path, with_report=True)
    _write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    _write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path, with_report=True)
    _write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    _write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    _write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    _write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(run_calls) == 1, calls
    args = run_calls[0]["args"]
    assert args["retry_feedback"] is None
    assert args["max_attempts"] == 3

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "verification_failed"

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert attempts[-1]["outcome"] == "verification_failed"