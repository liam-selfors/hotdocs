# hotdocs-criterion: sha256:1e333e5fac5512b19a4f883adb55f37516350d7d29c228583b24163f8e21f788
import json
import os
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = Path("verification") / "foo" / "generated-test" / "test_ac_foo_001.py"


DATA = '''
def _report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _license():
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.1,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret():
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
    }
'''


PROVENANCE_CHECKER = '''
class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:" + "0" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:" + "3" * 64,
                        "versions": {"python": "3.12.4"}, "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key")
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key")
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance")
    if HIT:
        return {"hit": True, "reason": None, "verification_report": _report(),
                "license_scan": _license(), "secret_scan": _secret(),
                "environment_changes": []}
    return {"hit": False, "reason": "spec changed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": []}


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance")
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
'''


SPEC_BUNDLE_ASSEMBLER = '''
def assemble(component_id, repo_root, mode="cold"):
    _log("assemble")
    return {"component_id": component_id, "spec_bundle_hash": "sha256:" + "0" * 64,
            "spec": "", "interface": "", "constraints": "",
            "dependency_interfaces": {}, "dependency_context": {}, "dependency_usage": {},
            "vars": {}, "glossary": "", "hint_code": None,
            "spec_bundle_parts": {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}}


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion")
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-001",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": ""}
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", exists=os.path.exists(TEST_FILE))
    generation_result = {
        "component_id": component_id, "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": model, "prompt_version": "v1", "cache_hit": False, "files": {},
        "model_call_error": {"category": "network", "message": "down"},
        "refused": None, "retry_feedback": retry_feedback, "mode": "single",
        "transcript_sha256": None, "turns": 1, "tool_calls": 0, "isolation": None,
    }
    return {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": [{"number": 1, "outcome": "generation_failed", "retry_feedback": [],
                      "error_category": "network", "surface_ok": None, "overall": None,
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": generation_result,
        "verification_report": None,
        "surface_report": None,
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures")

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record")
    return {"attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures")
    return []
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", exists=os.path.exists(TEST_FILE))
    return _report()
'''


LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan")
    return _license()


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''


SECRET_SCANNER = '''
def scan(repo_root):
    _log("secret_scan")
    return _secret()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _secret()


def gate_version(repo_root):
    return "secret_scanner@4.0.0"


def propose(repo_root):
    _log("propose")
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance")
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance")
    return None
'''


SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions")
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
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


def build_repo(root, hit):
    root.mkdir(parents=True, exist_ok=True)
    log = root / "calls.log"
    test_file = root / TEST_REL

    header = (
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "HIT = " + repr(hit) + "\n"
        "\n"
        "def _log(name, **extra):\n"
        "    entry = {'call': name}\n"
        "    entry.update(extra)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        + DATA
    )
    for (slug, module), body in STANDINS.items():
        d = root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body)

    comp = root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST do a thing.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "Given a thing\nWhen foo runs\nThen it does the thing\n"
    )

    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text("def test_x():\n    assert True\n")

    manifest = {
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "spec_bundle_parts": {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64},
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                       "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "pipeline_version": "v1",
        "gate_versions": {"compiler": "criterion-compiler@1.0.0"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-2",
        "verification_report": None,
        "license_scan": {},
        "secret_scan": {},
        "assets": [],
        "drivers": [],
    }
    (root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    (root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(manifest))
    return log, test_file


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def calls_named(calls, name):
    return [c for c in calls if c["call"] == name]


def test_miss_deletes_test_file_before_run_attempts(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build_repo(root, hit=False)
    assert test_file.exists()

    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(root),
    ])

    calls = read_calls(log)
    runs = calls_named(calls, "run_attempts")
    assert len(runs) == 1, calls
    assert runs[0]["exists"] is False


def test_hit_with_reauthor_reverifies_after_deleting(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build_repo(root, hit=True)
    assert test_file.exists()

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(root),
    ])

    calls = read_calls(log)
    assert code == 0, calls
    verifies = calls_named(calls, "verify")
    assert len(verifies) >= 1, calls
    assert all(v["exists"] is False for v in verifies)
    assert calls_named(calls, "run_attempts") == []
    assert len(calls_named(calls, "write_provenance")) == 1


def test_hit_without_reauthor_keeps_test_file(tmp_path):
    root = tmp_path / "repo"
    log, test_file = build_repo(root, hit=True)

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--repo-root=" + str(root),
    ])

    calls = read_calls(log)
    assert code == 0, calls
    assert test_file.exists()
    assert calls_named(calls, "verify") == []
    assert calls_named(calls, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    root = tmp_path / "repo"
    log, test_file = build_repo(root, hit=True)

    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(root),
    ])

    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, captured.err
    assert lines[0].startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in lines[0]
    assert read_calls(log) == []
    assert test_file.exists()