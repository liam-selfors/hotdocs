# hotdocs-criterion: sha256:7550231f91c8f4733c24f29e499cef60adb931efda4946727af6418f9de4dad0
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"

REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

LICENSE = {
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
}

SECRET = {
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
}

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:" + "a" * 64,
    "model": "m",
    "prompt_version": "v1",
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

MISS = {
    "hit": False,
    "reason": "spec changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": REPORT,
    "license_scan": LICENSE,
    "secret_scan": SECRET,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

REC_SRC = (
    "\n"
    "def _rec(name):\n"
    "    entry = {'call': name, 'exists': Path(_TEST_FILE).exists()}\n"
    "    with open(_LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
)

PROV_CHECKER_BODY = '''
class _Obj(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def current_sealed_key(component_id, repo_root):
    _rec("current_sealed_key")
    return None


def current_provenance_key(component_id, repo_root):
    _rec("current_provenance_key")
    return _Obj(
        spec_bundle_hash="sha256:" + "a" * 64,
        spec_bundle_parts={"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64},
        gate_versions={
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "generator": "generator@3.0.0+v11",
        },
        assets=[{"kind": "python", "path": ".", "definition_sha256": None,
                 "adapter_sha256": "sha256:" + "d" * 64,
                 "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        drivers=[],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _rec("check_provenance")
    return _CHECK_RESULT


def check_sealed_provenance(component_id, repo_root):
    _rec("check_sealed_provenance")
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''

ASSEMBLER_BODY = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _rec("assemble")
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _rec("assemble_criterion")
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
'''

LOOP_BODY = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _rec("run_attempts")
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": _GEN_RESULT,
        "verification_report": _REPORT,
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _rec("make_closures")

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

TRACKER_BODY = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _rec("write_attempt_record")
    return {"attempt_id": "2026-01-01T00:00:00Z-a1b2c3", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _rec("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _rec("last_requirement_failures")
    return []
'''

VERIFIER_BODY = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _rec("verify")
    return _REPORT
'''

LICENSE_BODY = '''
def scan(component_id, repo_root):
    _rec("license_scan")
    return _LICENSE


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_BODY = '''
def scan(repo_root):
    _rec("secret_scan")
    return _SECRET


def scan_files(paths, repo_root=None):
    _rec("secret_scan_files")
    return _SECRET


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    _rec("propose")
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

WRITER_BODY = '''
def write_provenance(component_id, inputs, repo_root):
    _rec("write_provenance")
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _rec("write_sealed_provenance")
    return None


def code_files(component_id, repo_root):
    _rec("code_files")
    return {}
'''

REVIEWER_BODY = '''
def open_contradictions(component_id, repo_root):
    _rec("open_contradictions")
    return []
'''


def _write_stub(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def _build(repo_root, check_result, with_manifest):
    log = repo_root / "calls.log"
    test_file = repo_root / TEST_REL
    header = (
        "import json\n"
        "from pathlib import Path\n\n"
        "_LOG = " + repr(str(log)) + "\n"
        "_TEST_FILE = " + repr(str(test_file)) + "\n"
        "_REPORT = " + repr(REPORT) + "\n"
        "_LICENSE = " + repr(LICENSE) + "\n"
        "_SECRET = " + repr(SECRET) + "\n"
        "_GEN_RESULT = " + repr(GEN_RESULT) + "\n"
        "_CHECK_RESULT = " + repr(check_result) + "\n"
        + REC_SRC
    )
    _write_stub(repo_root, "provenance-checker", header + PROV_CHECKER_BODY)
    _write_stub(repo_root, "spec-bundle-assembler", header + ASSEMBLER_BODY)
    _write_stub(repo_root, "generation-loop", header + LOOP_BODY)
    _write_stub(repo_root, "provenance-tracker", header + TRACKER_BODY)
    _write_stub(repo_root, "verifier-orchestrator", header + VERIFIER_BODY)
    _write_stub(repo_root, "license-scanner", header + LICENSE_BODY)
    _write_stub(repo_root, "secret-scanner", header + SECRET_BODY)
    _write_stub(repo_root, "provenance-writer", header + WRITER_BODY)
    _write_stub(repo_root, "spec-reviewer", header + REVIEWER_BODY)

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n"
    )

    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text("def test_x():\n    assert True\n")

    if with_manifest:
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
        gen_foo = repo_root / "gen" / "foo"
        gen_foo.mkdir(parents=True, exist_ok=True)
        (gen_foo / ".provenance.json").write_text(json.dumps(manifest))

    assert test_file.exists()
    return log, test_file


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _named(calls, name):
    return [c for c in calls if c["call"] == name]


def test_reauthor_on_miss_deletes_before_run_attempts(tmp_path):
    repo_root = tmp_path
    log, test_file = _build(repo_root, MISS, with_manifest=False)

    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])

    calls = _calls(log)
    ra = _named(calls, "run_attempts")
    assert ra, "run_attempts was not called; calls: " + repr(calls)
    assert ra[0]["exists"] is False


def test_reauthor_on_hit_reverifies_with_file_deleted(tmp_path):
    repo_root = tmp_path
    log, test_file = _build(repo_root, HIT, with_manifest=True)

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])

    calls = _calls(log)
    assert code == 0, repr(calls)
    v = _named(calls, "verify")
    assert v, "verify was not called; calls: " + repr(calls)
    assert v[0]["exists"] is False
    assert _named(calls, "run_attempts") == []
    assert len(_named(calls, "write_provenance")) == 1


def test_hit_without_reauthor_short_circuits(tmp_path):
    repo_root = tmp_path
    log, test_file = _build(repo_root, HIT, with_manifest=True)

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m",
        "--repo-root=" + str(repo_root),
    ])

    calls = _calls(log)
    assert code == 0, repr(calls)
    assert test_file.exists()
    assert _named(calls, "verify") == []
    assert _named(calls, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    repo_root = tmp_path
    log, test_file = _build(repo_root, HIT, with_manifest=True)
    capsys.readouterr()

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(repo_root),
    ])

    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "nothing on stderr"
    assert lines[0].startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in lines[0]
    assert _calls(log) == []