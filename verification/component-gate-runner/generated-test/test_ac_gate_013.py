# hotdocs-criterion: sha256:5cf145ac45415693ef7ba6852b9f5ac73af2602416723533363bb53d2603710d
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = '''
import json


def _j(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, dict):
        return {str(k): _j(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set, frozenset)):
        return [_j(x) for x in v]
    if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
        try:
            return _j(v.to_dict())
        except Exception:
            pass
    if callable(v):
        return "<callable>"
    if hasattr(v, "__dict__"):
        return {k: _j(x) for k, x in vars(v).items()
                if not k.startswith("_") and not callable(x)}
    return repr(v)


def _log(name, *args, **kwargs):
    with open(LOG, "a") as f:
        f.write(json.dumps({"fn": name, "args": _j(list(args)),
                            "kwargs": _j(kwargs)}) + "\\n")


def _V(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }
'''


PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:k"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@2"}
        self.assets = []
        self.drivers = []
        self.indirect_code = {}
        self.testing_hash = "sha256:e"

    def __getitem__(self, k):
        return getattr(self, k)

    def get(self, k, default=None):
        return getattr(self, k, default)


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions,
         repo_root, spec_bundle_parts)
    return {
        "hit": False,
        "reason": REASON,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id, repo_root)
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
    _log("assemble", component_id, repo_root, mode=mode)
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
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id, criterion_id, repo_root)
    raise PreconditionFailure("not used")


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id, repo_root)
    return {}
'''


GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model, seed, repo_root, llm_backend)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single",
                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts", component_id, bundle, repo_root, model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,
         allow_unisolated_exec=allow_unisolated_exec)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{
            "number": 1, "outcome": "passed", "retry_feedback": [],
            "error_category": None, "surface_ok": True, "overall": "pass",
            "failed_requirements": [], "transcript_sha256": None,
            "reauthored_tests": [],
        }],
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:h",
            "model": "m",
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
        "verification_report": _V(component_id),
        "surface_report": {"ok": True, "findings": []},
    }
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id, generation_result,
         verification_report, spec_bundle_hash, repo_root)
    return {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": _j(generation_result),
        "verification": _j(verification_report),
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0,
                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", repo_root)
    return {"scope": "whole-corpus", "ready": True, "components": {},
            "capabilities": {}, "secret_scan": None,
            "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id, repo_root)
    return []
'''


VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id, repo_root, judge=judge,
         test_author=test_author, mutate=mutate)
    return _V(component_id)
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id, repo_root)
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def gate_version(repo_root):
    _log("license_gate_version", repo_root)
    return "ls@1"
'''


SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan", repo_root)
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths, repo_root)
    return scan(repo_root)


def gate_version(repo_root):
    _log("secret_gate_version", repo_root)
    return "ss@1"


def propose(repo_root):
    _log("secret_propose", repo_root)
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''

class MissingInputError(Exception):
    pass


class InvalidSealedInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id, inputs, repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id, inputs, repo_root)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id, repo_root)
    return {}
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id, repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None,
          write_proposals=False, fresh=False):
    _log("check", targets, repo_root)
    return {"targets": targets, "criteria_checked": [], "findings": [],
            "gaps": [], "writable": {}, "lint_findings": [], "proposals": [],
            "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''


STAND_INS = {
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


def build_repo(tmp_path, reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = (
            "LOG = " + repr(str(log_path)) + "\n"
            + "REASON = " + repr(reason) + "\n"
            + PRELUDE
            + body
        )
        (d / (module + ".py")).write_text(source)
    # The committed manifest.
    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True, exist_ok=True)
    manifest = {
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
    (foo / ".provenance.json").write_text(json.dumps(manifest))
    return repo_root, log_path


def read_calls(log_path):
    calls = []
    for line in log_path.read_text().splitlines():
        if line.strip():
            calls.append(json.loads(line))
    return calls


def calls_named(calls, name):
    return [c for c in calls if c["fn"] == name]


def gen_field(value, name):
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


@pytest.mark.parametrize("reason", ["hash formula differs", "gates differ"])
def test_reverify_passes_without_generation(tmp_path, reason):
    repo_root, log_path = build_repo(tmp_path, reason)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert len(calls_named(calls, "verify")) == 1
    assert calls_named(calls, "run_attempts") == []
    assert calls_named(calls, "assemble") == []

    writes = calls_named(calls, "write_provenance")
    assert len(writes) == 1
    write = writes[0]
    args = write["args"]
    kwargs = write["kwargs"]
    if len(args) >= 2:
        inputs = args[1]
    else:
        inputs = kwargs["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@2"}
    generation_result = inputs["generation_result"]
    assert gen_field(generation_result, "spec_bundle_hash") == "sha256:k"

    assert field(result, "reverified") is True


def test_gate_versions_differ_is_not_reverified(tmp_path):
    repo_root, log_path = build_repo(tmp_path, "gate_versions differ")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_calls(log_path)
    assert calls_named(calls, "verify") == []
    assert len(calls_named(calls, "run_attempts")) == 1
    assert field(result, "reverified") is False