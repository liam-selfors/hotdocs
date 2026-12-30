# hotdocs-criterion: sha256:52f15f01ef44aa75250d52d36b6404094965bb9b3f64311e11a753ece2454185
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "def _log(name, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(name + ' ' + repr(sorted(kw)) + '\\n')\n"
)


PROVENANCE_CHECKER = '''
import types


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key")
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key")
    return types.SimpleNamespace(
        spec_bundle_hash="sha256:h",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={"verifier": "v@1"},
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash="sha256:e",
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance")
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
    _log("check_sealed_provenance")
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


SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble")
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:h",
        "spec": "spec",
        "interface": "interface",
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
    _log("assemble_criterion")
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
    _log("criterion_headers")
    return {"AC-FOO-001": "# old test"}
'''


GENERATION_LOOP = '''
from pathlib import Path


def _report(component_id, passed):
    criteria = []
    if not passed:
        criteria = [{
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "m", "expected": 1, "actual": 2},
            "failure_origin": "implementation",
        }]
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": {} if passed else {"R-FOO-001": "fail"},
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
        "overall": "pass" if passed else "fail",
    }


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts")
    root = Path(repo_root)
    g = root / "gen" / "foo"
    g.mkdir(parents=True, exist_ok=True)
    (g / "foo.py").write_text("new = 2", encoding="utf-8")
    t = root / "verification" / "foo" / "generated-test"
    t.mkdir(parents=True, exist_ok=True)
    (t / "test_ac_foo_002.py").write_text("# new test", encoding="utf-8")
    outcome = "passed" if PASSED else "verification_failed"
    return {
        "passed": PASSED,
        "stop_reason": "passed" if PASSED else "max_attempts",
        "attempts": [{
            "number": 1,
            "outcome": outcome,
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "pass" if PASSED else "fail",
            "failed_requirements": [] if PASSED else ["R-FOO-001"],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }],
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:h",
            "model": "m",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {"foo.py": "new = 2"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _report(component_id, PASSED),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures")

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")
'''


PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record")
    return {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify")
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


LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan")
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
    return "ls@1"
'''


SECRET_SCANNER = '''
def scan(repo_root):
    _log("secret_scan")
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
    return scan(repo_root)


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance")
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance")
    return None


def code_files(component_id, repo_root):
    _log("code_files")
    return {}
'''


SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions")
    return []
'''


def write_fake(repo_root, slug, source, log_path, extra=""):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG = " + repr(str(log_path)) + "\n" + extra + LOG_HELPER + source
    (d / (module + ".py")).write_text(text, encoding="utf-8")


def build_repo(repo_root, passed, pre_existing):
    log_path = repo_root / "calls.log"
    write_fake(repo_root, "provenance-checker", PROVENANCE_CHECKER, log_path)
    write_fake(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log_path)
    write_fake(repo_root, "generation-loop", GENERATION_LOOP, log_path,
               extra="PASSED = " + repr(passed) + "\n")
    write_fake(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log_path)
    write_fake(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log_path)
    write_fake(repo_root, "license-scanner", LICENSE_SCANNER, log_path)
    write_fake(repo_root, "secret-scanner", SECRET_SCANNER, log_path)
    write_fake(repo_root, "provenance-writer", PROVENANCE_WRITER, log_path)
    write_fake(repo_root, "spec-reviewer", SPEC_REVIEWER, log_path)

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n\n## Purpose\n\nFoo.\n",
        encoding="utf-8",
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\nGiven a foo\nWhen it runs\nThen it works\n```\n",
        encoding="utf-8",
    )

    if pre_existing:
        g = repo_root / "gen" / "foo"
        g.mkdir(parents=True, exist_ok=True)
        (g / "foo.py").write_text("old = 1", encoding="utf-8")
        t = repo_root / "verification" / "foo" / "generated-test"
        t.mkdir(parents=True, exist_ok=True)
        (t / "test_ac_foo_001.py").write_text("# old test", encoding="utf-8")
    return log_path


def run(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, "m")


def test_blocked_run_keeps_last_verified_files_and_moves_failed_ones(tmp_path):
    repo_root = tmp_path
    log_path = build_repo(repo_root, passed=False, pre_existing=True)

    result = run(repo_root)

    assert "run_attempts" in log_path.read_text(encoding="utf-8")
    assert field(result, "blocked") is True
    assert (repo_root / "gen" / "foo" / "foo.py").read_text(encoding="utf-8") == "old = 1"
    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    names = sorted(p.name for p in tests_dir.iterdir() if p.name != "__pycache__")
    assert names == ["test_ac_foo_001.py"]
    assert (tests_dir / "test_ac_foo_001.py").read_text(encoding="utf-8") == "# old test"
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text(encoding="utf-8") == "new = 2"
    assert (
        failed / "verification" / "generated-test" / "test_ac_foo_002.py"
    ).read_text(encoding="utf-8") == "# new test"


def test_blocked_run_removes_directories_that_did_not_exist(tmp_path):
    repo_root = tmp_path
    log_path = build_repo(repo_root, passed=False, pre_existing=False)

    result = run(repo_root)

    assert "run_attempts" in log_path.read_text(encoding="utf-8")
    assert field(result, "blocked") is True
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()
    failed = repo_root / ".hotdocs" / "failed" / "comp-foo"
    assert (failed / "gen" / "foo.py").read_text(encoding="utf-8") == "new = 2"


def test_passing_run_keeps_new_files_and_writes_no_failed_copy(tmp_path):
    repo_root = tmp_path
    log_path = build_repo(repo_root, passed=True, pre_existing=True)

    result = run(repo_root)

    assert "run_attempts" in log_path.read_text(encoding="utf-8")
    assert field(result, "blocked") is False
    assert (repo_root / "gen" / "foo" / "foo.py").read_text(encoding="utf-8") == "new = 2"
    assert not (repo_root / ".hotdocs" / "failed" / "comp-foo").exists()