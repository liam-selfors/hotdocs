# hotdocs-criterion: sha256:f7bcc6923f5607d884f420c7da73aaca57c1fec688f630c29d8202f8c91fa3ef
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = r'''
import json as _json

def _log(name, *args):
    with open(LOG, "a", encoding="utf-8") as _f:
        _f.write(_json.dumps({"fn": name, "args": [repr(a) for a in args]}) + "\n")


def _V(component_id, overall="pass"):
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
        "overall": overall,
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

PROVENANCE_CHECKER = r'''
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
    _log("current_sealed_key", component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id)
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
    _log("check_sealed_provenance", component_id)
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

SPEC_BUNDLE_ASSEMBLER = r'''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id)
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
    _log("assemble_criterion", component_id)
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": "",
        "criterion_text": "",
        "requirement_text": "",
        "interface": "",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id)
    return {}
'''

GENERATION_LOOP = r'''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": {
            "component_id": component_id, "spec_bundle_hash": "sha256:h", "model": "m",
            "prompt_version": "v1", "cache_hit": False, "files": {"foo.py": "x = 1\n"},
            "model_call_error": None, "refused": None, "retry_feedback": None,
            "mode": "single", "transcript_sha256": None, "turns": 1, "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _V(component_id),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

VERIFIER_ORCHESTRATOR = r'''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id)
    return _V(component_id, "pass")
'''

LICENSE_SCANNER = r'''
def scan(component_id, repo_root):
    _log("license_scan", component_id)
    return _L(component_id)


def gate_version(repo_root):
    return "ls@1"
'''

SECRET_SCANNER = r'''
def scan(repo_root):
    _log("secret_scan")
    return _S()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    r = _S()
    r["scope"] = "precommit"
    return r


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = r'''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id)
    return {}
'''

PROVENANCE_TRACKER = r'''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": generation_result,
        "verification": verification_report,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    return []
'''

SPEC_REVIEWER = r'''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id)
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

STAND_INS = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def component_md(component_id, slug):
    return (
        "---\n"
        "id: " + component_id + "\n"
        "title: " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = "LOG = " + repr(str(log)) + "\n" + COMMON + "\n" + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")

    bar = repo_root / "specs" / "components" / "bar"
    bar.mkdir(parents=True)
    (bar / "component.md").write_text(component_md("comp-bar", "bar"), encoding="utf-8")

    baz = repo_root / "specs" / "components" / "baz"
    (baz / "acceptance").mkdir(parents=True)
    (baz / "component.md").write_text(component_md("comp-baz", "baz"), encoding="utf-8")
    (baz / "acceptance" / "AC-BAZ-001.md").write_text(
        "# AC-BAZ-001\n\nCovers: R-BAZ-001\nKind: llm-judge\n", encoding="utf-8"
    )

    gen_bar = repo_root / "gen" / "bar"
    gen_bar.mkdir(parents=True)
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
    (gen_bar / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    return repo_root, log


def read_calls(log):
    calls = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            calls.append(json.loads(line))
    return calls


def test_named_components_without_model(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "--reverify-only", "comp-baz", "comp-bar",
         "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    assert rc == 1, captured
    lines = captured.out.splitlines()
    expected = [
        "comp-baz: model_needed",
        "note: comp-baz needs a model to re-verify AC-BAZ-001: pass --model=<provider>:<model>",
        "comp-bar: reverified",
    ]
    positions = []
    start = 0
    for want in expected:
        assert want in lines[start:], (want, lines)
        idx = lines.index(want, start)
        positions.append(idx)
        start = idx + 1
    assert positions == sorted(positions)
    assert captured.err == ""
    assert not any(c["fn"] == "make_closures" for c in read_calls(log))


def test_all_stale_without_model(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "--reverify-only", "--all-stale",
         "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    assert rc == 1, captured
    lines = [l for l in captured.out.splitlines() if l.strip()]
    assert lines, captured
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 0 current"


def test_bar_alone_without_model(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "--reverify-only", "comp-bar",
         "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    assert rc == 0, captured