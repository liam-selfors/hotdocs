# hotdocs-criterion: sha256:5d1f359bbb4ec8de9a39c3cf757e3dc291fe5183dd016556769fe207cdf2b0d2
import json
from pathlib import Path

import component_gate_runner


H1 = "# hotdocs-criterion: sha256:" + "1" * 64
H0 = "# hotdocs-criterion: sha256:" + "0" * 64
NEED_MODEL_TAIL = ": pass --model=<provider>:<model>"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


_COMMON_BODY = '''

def _desc(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return {"type": type(v).__name__, "value": v}
    return {"type": type(v).__name__, "str": str(v), "id": id(v)}


def _log(fn, args, kwargs, extra=None):
    rec = {"fn": fn, "args": [_desc(a) for a in args],
           "kwargs": {k: _desc(v) for k, v in kwargs.items()}}
    if extra is not None:
        rec["extra"] = extra
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\\n")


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


def _L(component_id):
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


def _S():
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
'''


def _common(log_path):
    return "import json\n" + "LOG = " + repr(str(log_path)) + "\n" + _COMMON_BODY


_CHECKER_BODY = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:h"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@1"}
        self.assets = []
        self.drivers = []
        self.indirect_code = {}
        self.testing_hash = "sha256:e"


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", (component_id, repo_root), {})
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", (component_id, repo_root), {})
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", (component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts), {})
    return {
        "hit": False,
        "reason": REASON,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": ["n1"],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", (component_id, repo_root), {})
    return {
        "hit": False,
        "sealed": False,
        "reason": "not_sealed",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }
'''


_ASSEMBLER_BODY = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", (component_id, repo_root), {"mode": mode})
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:h",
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
    _log("assemble_criterion", (component_id, criterion_id, repo_root), {})
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "R-FOO-001",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", (component_id, repo_root), {})
    return dict(HEADERS)
'''


_LOOP_BODY = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    _log("make_closures", (model, seed, repo_root, llm_backend), {},
         {"test_author": id(test_author), "judge": id(judge)})
    make_closures.kept = (test_author, judge)
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", (component_id, bundle, repo_root, model), {"mode": mode})
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": {
            "component_id": component_id, "spec_bundle_hash": "sha256:h", "model": "m",
            "prompt_version": "v1", "cache_hit": False, "files": {"foo.py": "x = 1\\n"},
            "model_call_error": None, "refused": None, "retry_feedback": None,
            "mode": "single", "transcript_sha256": None, "turns": 1, "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _V(component_id),
        "surface_report": {"ok": True, "findings": []},
    }
'''


_VERIFIER_BODY = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(*args, **kwargs):
    _log("verify", args, kwargs)
    cid = args[0] if args else kwargs.get("component_id")
    return _V(cid)
'''


_LICENSE_BODY = '''

def scan(component_id, repo_root):
    _log("license_scan", (component_id, repo_root), {})
    return _L(component_id)


def gate_version(repo_root):
    _log("license_gate_version", (repo_root,), {})
    return "ls@1"
'''


_SECRET_BODY = '''

class AllowlistInvalidError(Exception):
    pass


def scan(repo_root):
    _log("secret_scan", (repo_root,), {})
    return _S()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", (paths, repo_root), {})
    r = _S()
    r["scope"] = "precommit"
    return r


def gate_version(repo_root):
    _log("secret_gate_version", (repo_root,), {})
    return "ss@1"


def propose(repo_root):
    _log("secret_propose", (repo_root,), {})
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


_WRITER_BODY = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", (component_id, inputs, repo_root), {})
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", (component_id, inputs, repo_root), {})
    return None


def code_files(component_id, repo_root):
    _log("code_files", (component_id, repo_root), {})
    return {}
'''


_TRACKER_BODY = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", (component_id, generation_result, verification_report, spec_bundle_hash, repo_root), {})
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", (repo_root,), {})
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", (component_id, repo_root), {})
    return []
'''


_REVIEWER_BODY = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", (component_id, repo_root), {})
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("review_check", (targets, repo_root, model), {})
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''


def write_stand_ins(repo, log_path, reason):
    common = _common(log_path)
    files = {
        "provenance-checker/provenance_checker.py":
            common + "\nREASON = " + repr(reason) + "\n" + _CHECKER_BODY,
        "spec-bundle-assembler/spec_bundle_assembler.py":
            common + "\nHEADERS = " + repr({"AC-FOO-001": H1}) + "\n" + _ASSEMBLER_BODY,
        "generation-loop/generation_loop.py": common + _LOOP_BODY,
        "verifier-orchestrator/verifier_orchestrator.py": common + _VERIFIER_BODY,
        "license-scanner/license_scanner.py": common + _LICENSE_BODY,
        "secret-scanner/secret_scanner.py": common + _SECRET_BODY,
        "provenance-writer/provenance_writer.py": common + _WRITER_BODY,
        "provenance-tracker/provenance_tracker.py": common + _TRACKER_BODY,
        "spec-reviewer/spec_reviewer.py": common + _REVIEWER_BODY,
    }
    for rel, src in files.items():
        p = repo / "gen" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src, encoding="utf-8")


def build_repo(tmp_path, *, test_first_line=H1, with_test=True, with_ac2=False,
               reason="hash formula differs"):
    repo = tmp_path / "repo"
    repo.mkdir()
    log_path = tmp_path / "calls.log"
    write_stand_ins(repo, log_path, reason)

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {"mode": "agentic", "generator_version": "g@1",
                       "transcript_sha256": None, "turns": 4, "tool_calls": 7,
                       "isolation": "seatbelt"},
    }
    gen_foo = repo / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    (gen_foo / "foo.py").write_text("x = 1", encoding="utf-8")

    acc = repo / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n", encoding="utf-8")
    if with_ac2:
        (acc / "AC-FOO-002.md").write_text(
            "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n", encoding="utf-8")

    gt = repo / "verification" / "foo" / "generated-test"
    gt.mkdir(parents=True)
    if with_test:
        (gt / "test_ac_foo_001.py").write_text(
            test_first_line + "\n" + "def test_x():\n    assert True\n", encoding="utf-8")
    return repo, log_path


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls(log, fn):
    return [r for r in log if r["fn"] == fn]


def bind_verify(rec):
    names = ["component_id", "repo_root", "judge", "test_author"]
    bound = dict(zip(names, rec["args"]))
    bound.update(rec["kwargs"])
    return bound


def snapshot(repo):
    out = {}
    for base in ("gen/foo", "verification/foo"):
        root = repo / base
        if root.exists():
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    out[p.relative_to(repo).as_posix()] = p.read_bytes()
    return out


def call(repo, model):
    return component_gate_runner.run_component_gates("comp-foo", repo, model, reverify_only=True)


def test_no_model_needed_reverifies_with_plain_verify(tmp_path):
    repo, log_path = build_repo(tmp_path)
    result = call(repo, None)
    log = read_log(log_path)

    assert calls(log, "make_closures") == []
    vcalls = calls(log, "verify")
    assert len(vcalls) == 1
    bound = bind_verify(vcalls[0])
    assert set(bound) == {"component_id", "repo_root"}
    assert bound["component_id"]["value"] == "comp-foo"
    assert bound["repo_root"]["type"] == type(repo).__name__
    assert bound["repo_root"]["str"] == str(repo)

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert list(field(result, "notes")) == ["n1"]
    assert len(calls(log, "write_provenance")) == 1


def test_model_needed_blocks_without_calls(tmp_path):
    repo, log_path = build_repo(tmp_path, test_first_line=H0, with_ac2=True)
    g = snapshot(repo)
    result = call(repo, None)
    log = read_log(log_path)

    assert field(result, "blocked") is True
    assert field(result, "reverified") is False
    assert field(result, "block_reason") == "model_needed"
    assert field(result, "miss_reason") == "hash formula differs"
    assert field(result, "verification") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert list(field(result, "notes")) == [
        "n1",
        "comp-foo needs a model to re-verify AC-FOO-001, AC-FOO-002" + NEED_MODEL_TAIL,
    ]
    assert calls(log, "make_closures") == []
    assert calls(log, "verify") == []
    assert calls(log, "license_scan") == []
    assert calls(log, "secret_scan") == []
    assert calls(log, "write_provenance") == []
    assert snapshot(repo) == g


def test_with_model_uses_closures(tmp_path):
    repo, log_path = build_repo(tmp_path, test_first_line=H0, with_ac2=True)
    result = call(repo, "m")
    log = read_log(log_path)

    mc = calls(log, "make_closures")
    assert len(mc) == 1
    assert calls(log, "criterion_headers") == []
    vcalls = calls(log, "verify")
    assert len(vcalls) == 1
    bound = bind_verify(vcalls[0])
    assert "judge" in bound and "test_author" in bound
    assert bound["judge"].get("id") == mc[0]["extra"]["judge"]
    assert bound["test_author"].get("id") == mc[0]["extra"]["test_author"]
    assert field(result, "reverified") is True


def test_missing_test_alone_needs_model(tmp_path):
    repo, log_path = build_repo(tmp_path, with_test=False, with_ac2=False)
    result = call(repo, None)

    assert field(result, "block_reason") == "model_needed"
    notes = list(field(result, "notes"))
    assert notes
    assert notes[-1] == "comp-foo needs a model to re-verify AC-FOO-001" + NEED_MODEL_TAIL


def test_refused_miss_is_refused_not_model_needed(tmp_path):
    repo, log_path = build_repo(tmp_path, test_first_line=H0, with_ac2=True,
                                reason="spec_bundle_hash differs")
    result = call(repo, None)

    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == "spec_bundle_hash differs"
    assert list(field(result, "notes")) == ["n1"]