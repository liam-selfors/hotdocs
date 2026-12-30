# hotdocs-criterion: sha256:259314e8455981956539854625de2b822fd9649e28566712fd02939937a83491
import json
from pathlib import Path

import component_gate_runner


COMMON = '''
import json


def _log(name, *args, **kwargs):
    with open(CFG["log"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"call": name,
                            "args": [repr(a) for a in args],
                            "kwargs": {k: repr(v) for k, v in kwargs.items()}}) + "\\n")


def _v(component_id):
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


def _l(component_id):
    d = {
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
    d.update(CFG.get("license", {}))
    return d


def _s():
    d = {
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
    d.update(CFG.get("secret", {}))
    return d
'''


PROVENANCE_CHECKER = '''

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
    _log("current_sealed_key", component_id, repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)
    if CFG["hit"]:
        return {
            "hit": True,
            "reason": None,
            "verification_report": _v(component_id),
            "license_scan": _l(component_id),
            "secret_scan": _s(),
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
            "notes": [],
        }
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
    _log("check_sealed_provenance", component_id, repo_root)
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
    _log("assemble", component_id, repo_root, mode=mode)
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
    _log("assemble_criterion", component_id, criterion_id, repo_root)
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
    _log("criterion_headers", component_id, repo_root)
    return {}
'''


GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id, bundle, repo_root, model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed,
         llm_backend=llm_backend, allow_unisolated_exec=allow_unisolated_exec)
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{
            "number": 1,
            "outcome": "passed",
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "pass",
            "failed_requirements": [],
            "transcript_sha256": None,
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
        "verification_report": _v(component_id),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model, seed, repo_root, llm_backend)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", repo_root)
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
        "notes": [],
    }


def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id, generation_result, verification_report,
         spec_bundle_hash, repo_root)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id, repo_root)
    return []


def main(argv=None):
    return 0
'''


VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id, repo_root, judge=judge, test_author=test_author, mutate=mutate)
    return _v(component_id)


def main(argv=None):
    return 0
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id, repo_root)
    return _l(component_id)


def gate_version(repo_root):
    return "ls@1"


def main(argv=None):
    return 0
'''


SECRET_SCANNER = '''

class AllowlistInvalidError(Exception):
    pass


def scan(repo_root):
    _log("secret_scan", repo_root)
    return _s()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths, repo_root)
    return _s()


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}


def main(argv=None):
    return 0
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


def main(argv=None):
    return 0
'''


SPEC_REVIEWER = '''

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", targets, repo_root)
    return {
        "targets": list(targets),
        "criteria_checked": [],
        "findings": [],
        "gaps": [],
        "writable": {},
        "lint_findings": [],
        "proposals": [],
        "cached": [],
        "degraded": False,
    }


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id, repo_root)
    return list(CFG.get("contradictions", []))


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


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "A fixture component.\n"
)


def make_repo(tmp_path, name, cfg):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log = tmp_path / (name + ".log")
    full_cfg = dict(cfg)
    full_cfg["log"] = str(log)
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        source = "CFG = " + repr(full_cfg) + "\n" + COMMON + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")
    return repo_root


def run_main(repo_root, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv = argv + list(extra)
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_miss_with_passing_attempt_prints_status_attempt_and_scan_lines(tmp_path, capsys):
    repo_root = make_repo(tmp_path, "miss_pass", {
        "hit": False,
        "license": {"blocked": False},
        "secret": {"flagged": False},
    })
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]


def test_short_circuiting_hit_prints_hit_and_stored_scan_lines(tmp_path, capsys):
    repo_root = make_repo(tmp_path, "hit", {
        "hit": True,
        "license": {"blocked": False},
        "secret": {"flagged": True},
    })
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]


def test_spec_contradiction_prints_null_scan_values_and_exits_1(tmp_path, capsys):
    repo_root = make_repo(tmp_path, "contradiction", {
        "hit": False,
        "contradictions": [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}],
    })
    code, out = run_main(repo_root, capsys)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]


def test_json_format_prints_exactly_one_json_line(tmp_path, capsys):
    repo_root = make_repo(tmp_path, "miss_json", {
        "hit": False,
        "license": {"blocked": False},
        "secret": {"flagged": False},
    })
    code, out = run_main(repo_root, capsys, ["--format=json"])
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.rstrip("\n") == lines[0]
    json.loads(lines[0])