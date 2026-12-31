# hotdocs-criterion: sha256:5119569c59c97cc2b40062ed86fef3534010126441ddf9257a63d62bfd413fc1
import json
from pathlib import Path

import component_gate_runner


NOAUTHOR = "test authoring failed: none: no test author"
H1 = "# hotdocs-criterion: sha256:" + "1" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = '''
import json
import pathlib


def _enc(v):
    if isinstance(v, pathlib.PurePath):
        return {"__path__": str(v)}
    if isinstance(v, (list, tuple)):
        return [_enc(x) for x in v]
    if isinstance(v, dict):
        return dict((str(k), _enc(x)) for k, x in v.items())
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return {"__repr__": repr(v)}


def _log(fn, args):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"fn": fn, "args": _enc(args)}) + "\\n")


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getitem__(self, name):
        return self.__dict__[name]

    def get(self, name, default=None):
        return self.__dict__.get(name, default)


_UNSET = object()
'''


PROVENANCE_CHECKER = '''
def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", {"component_id": component_id, "repo_root": repo_root})
    if not SEALED:
        return None
    return _Obj(
        owners=["pipeline-team"],
        source_path="pipeline/foo/",
        source_hash="sha256:k",
        verifier_version="verifier-orchestrator@2.0.0",
    )


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", {"component_id": component_id, "repo_root": repo_root})
    return _Obj(
        spec_bundle_hash="sha256:h",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={"verifier": "v@1"},
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash="sha256:e",
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", {"component_id": component_id, "repo_root": repo_root})
    return {
        "hit": False,
        "reason": "hash formula differs",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", {"component_id": component_id, "repo_root": repo_root})
    return SEALED_CHECK
'''


SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", {"component_id": component_id, "repo_root": repo_root, "mode": mode})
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
    _log("assemble_criterion", {"component_id": component_id, "criterion_id": criterion_id})
    return {"component_id": component_id, "criterion_id": criterion_id}


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", {"component_id": component_id, "repo_root": repo_root})
    return dict(HEADERS)
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", {"model": model, "seed": seed, "repo_root": repo_root})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", {"component_id": component_id})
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
        "verification_report": dict(REPORT),
        "surface_report": {"ok": True, "findings": []},
    }
'''


PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", {"component_id": component_id})
    return {"attempt_id": "a", "component_id": component_id, "timestamp": "2026-01-01T00:00:00Z",
            "spec_bundle_hash": spec_bundle_hash, "generation": {}, "verification": None}
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id=_UNSET, repo_root=_UNSET, judge=_UNSET, test_author=_UNSET, *, mutate=_UNSET):
    given = {}
    for name, value in (("component_id", component_id), ("repo_root", repo_root),
                        ("judge", judge), ("test_author", test_author), ("mutate", mutate)):
        if value is not _UNSET:
            given[name] = value
    _log("verify", given)
    return REPORT
'''


LICENSE_SCANNER = '''
def gate_version(repo_root):
    return "ls@1"


def scan(component_id, repo_root):
    _log("license_scan", {"component_id": component_id, "repo_root": repo_root})
    return {"component_id": component_id, "gate_version": "ls@1", "evaluated": False,
            "reason": "no-reference-corpus", "similarity_score": None, "block_threshold": None,
            "blocked": False, "matches": [], "notified": False,
            "notification_delivery_error": None, "cache_hit": False}
'''


SECRET_SCANNER = '''
def gate_version(repo_root):
    return "ss@1"


def scan(repo_root):
    _log("secret_scan", {"repo_root": repo_root})
    return {"scope": "full", "gate_version": "ss@1", "flagged": False, "matches": [],
            "allowed": [], "digests": [], "unused_allowlist_entries": [], "notified": False,
            "notification_delivery_error": None, "cache_hit": False}
'''


PROVENANCE_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", {"component_id": component_id})
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", {"component_id": component_id})
    return None


def code_files(component_id, repo_root):
    return {}
'''


SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", {"component_id": component_id})
    return []
'''


def criterion(cid, covers, result, origin=None, message=None):
    entry = {"id": cid, "covers": covers, "kind": "generated-test", "result": result}
    if result == "fail":
        entry["failure_detail"] = {"message": message, "expected": None, "actual": None}
        entry["failure_origin"] = origin
    return entry


def make_report(criteria, overall, **overrides):
    report = {
        "component_id": "comp-foo",
        "criteria": criteria,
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
        "overall": overall,
    }
    report.update(overrides)
    return report


def write_module(repo_root, slug, module, log, extra, body):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log)) + "\n" + extra + PRELUDE + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def build(tmp_path, name, report, sealed=False, sealed_check=None, llm_judge=False):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log = tmp_path / (name + ".log")
    log.write_text("", encoding="utf-8")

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
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    (repo_root / "gen" / "foo" / "foo.py").write_text("x = 1", encoding="utf-8")

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n", encoding="utf-8")
    if llm_judge:
        (acc / "AC-FOO-002.md").write_text(
            "# AC-FOO-002\n\nCovers: R-FOO-001\nKind: llm-judge\n", encoding="utf-8")

    tests = repo_root / "verification" / "foo" / "generated-test"
    tests.mkdir(parents=True)
    (tests / "test_ac_foo_001.py").write_text(
        H1 + "\n\n\ndef test_ac_foo_001():\n    assert True\n", encoding="utf-8")

    write_module(repo_root, "provenance-checker", "provenance_checker", log,
                 "SEALED = " + repr(sealed) + "\nSEALED_CHECK = " + repr(sealed_check) + "\n",
                 PROVENANCE_CHECKER)
    write_module(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", log,
                 "HEADERS = " + repr({"AC-FOO-001": H1}) + "\n", SPEC_BUNDLE_ASSEMBLER)
    write_module(repo_root, "generation-loop", "generation_loop", log,
                 "REPORT = " + repr(report) + "\n", GENERATION_LOOP)
    write_module(repo_root, "provenance-tracker", "provenance_tracker", log, "", PROVENANCE_TRACKER)
    write_module(repo_root, "verifier-orchestrator", "verifier_orchestrator", log,
                 "REPORT = " + repr(report) + "\n", VERIFIER_ORCHESTRATOR)
    write_module(repo_root, "license-scanner", "license_scanner", log, "", LICENSE_SCANNER)
    write_module(repo_root, "secret-scanner", "secret_scanner", log, "", SECRET_SCANNER)
    write_module(repo_root, "provenance-writer", "provenance_writer", log, "", PROVENANCE_WRITER)
    write_module(repo_root, "spec-reviewer", "spec_reviewer", log, "", SPEC_REVIEWER)
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls(entries, fn):
    return [e for e in entries if e["fn"] == fn]


def call(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, None, reverify_only=True)


SEALED_MISS = {
    "hit": False,
    "sealed": True,
    "reason": "source_hash differs",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}


def test_no_author_failure_needs_a_model(tmp_path):
    report = make_report(
        [criterion("AC-FOO-001", "R-FOO-001", "fail", "test", NOAUTHOR)], "fail")
    repo_root, log = build(tmp_path, "s1", report)
    result = call(repo_root)
    entries = read_log(log)

    assert len(calls(entries, "verify")) == 1
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_needed"
    assert field(result, "verification") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert field(result, "notes") == [
        "comp-foo needs a model to re-verify AC-FOO-001: pass --model=<provider>:<model>"
    ]
    assert calls(entries, "write_provenance") == []
    assert calls(entries, "make_closures") == []


def test_other_failure_is_reverify_failed(tmp_path):
    report = make_report(
        [criterion("AC-FOO-001", "R-FOO-001", "fail", "test", NOAUTHOR),
         criterion("AC-FOO-003", "R-FOO-003", "fail", "implementation", "boom")],
        "fail")
    repo_root, log = build(tmp_path, "s2", report)
    result = call(repo_root)

    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "verification") == report
    assert field(result, "notes") == []


def test_mutation_failure_is_reverify_failed(tmp_path):
    report = make_report(
        [criterion("AC-FOO-001", "R-FOO-001", "pass")], "fail",
        mutation_score=0.5, mutation_killed=5)
    repo_root, log = build(tmp_path, "s3", report)
    result = call(repo_root)

    assert field(result, "block_reason") == "reverify_failed"


def test_sealed_component_verifies_without_model(tmp_path):
    report = make_report([criterion("AC-FOO-001", "R-FOO-001", "pass")], "pass")
    repo_root, log = build(tmp_path, "s4", report, sealed=True, sealed_check=SEALED_MISS)
    result = call(repo_root)
    entries = read_log(log)

    verify_calls = calls(entries, "verify")
    assert len(verify_calls) == 1
    assert verify_calls[0]["args"] == {
        "component_id": "comp-foo",
        "repo_root": {"__path__": str(repo_root)},
    }
    assert calls(entries, "make_closures") == []
    assert calls(entries, "criterion_headers") == []
    assert len(calls(entries, "write_sealed_provenance")) == 1
    assert field(result, "blocked") is False


def test_sealed_component_with_llm_judge_needs_a_model(tmp_path):
    report = make_report([criterion("AC-FOO-001", "R-FOO-001", "pass")], "pass")
    repo_root, log = build(tmp_path, "s5", report, sealed=True, sealed_check=SEALED_MISS,
                           llm_judge=True)
    result = call(repo_root)
    entries = read_log(log)

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "model_needed"
    assert field(result, "miss_reason") is None
    assert field(result, "notes") == [
        "comp-foo needs a model to re-verify AC-FOO-002: pass --model=<provider>:<model>"
    ]
    assert calls(entries, "make_closures") == []
    assert calls(entries, "verify") == []
    assert calls(entries, "license_scan") == []
    assert calls(entries, "secret_scan") == []
    assert calls(entries, "write_sealed_provenance") == []