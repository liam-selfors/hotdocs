# hotdocs-criterion: sha256:3dddfb38e2d88bf1e318374db34b9d516e6b2366f1d117a458e62fc54399a2a2
import json
from pathlib import Path

import component_gate_runner


PRELUDE = '''
import json


def _log(name, *args, **kwargs):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": name, "args": [repr(a) for a in args],
                             "kwargs": {k: repr(v) for k, v in kwargs.items()}}) + "\\n")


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


def _L(component_id, blocked=False):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _S(flagged=False):
    matches = []
    if flagged:
        matches = [{"rule_id": "AWS Access Key", "risk_tier": "high",
                    "file": "gen/foo/config.py", "line": 12}]
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": flagged,
        "matches": matches,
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
        self.spec_bundle_hash = "sha256:h"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@1"}
        self.assets = []
        self.drivers = []
        self.indirect_code = {}
        self.testing_hash = "sha256:e"

    def __getitem__(self, name):
        return getattr(self, name)

    def get(self, name, default=None):
        return getattr(self, name, default)


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)
    if HIT:
        return {
            "hit": True,
            "reason": None,
            "verification_report": _V(component_id),
            "license_scan": _L(component_id, blocked=False),
            "secret_scan": _S(flagged=SECRET_FLAGGED),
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
    _log("run_attempts", component_id, repo_root, model, mode=mode, max_attempts=max_attempts,
         retry_feedback=retry_feedback, seed=seed)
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


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model, seed, repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id, spec_bundle_hash, repo_root)
    return {
        "attempt_id": "2026-10-25T14:32:01Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-10-25T14:32:01Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness", repo_root)
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log("last_requirement_failures", component_id, repo_root)
    return []
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id, repo_root, mutate=mutate)
    return _V(component_id)
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id, repo_root)
    return _L(component_id, blocked=False)


def gate_version(repo_root):
    return "ls@1"
'''


SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan", repo_root)
    return _S(flagged=False)


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths, repo_root)
    s = _S(flagged=False)
    s["scope"] = "precommit"
    return s


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''

def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id, repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id, repo_root)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id, repo_root)
    return {}
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id, repo_root)
    return CONTRADICTIONS


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", targets, repo_root)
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root, log_path, hit=False, secret_flagged=False, contradictions=None):
    if contradictions is None:
        contradictions = []
    header = (
        "LOG = " + repr(str(log_path)) + "\n"
        + "HIT = " + repr(hit) + "\n"
        + "SECRET_FLAGGED = " + repr(secret_flagged) + "\n"
        + "CONTRADICTIONS = " + repr(contradictions) + "\n"
    )
    modules = {
        "provenance-checker": PROVENANCE_CHECKER,
        "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
        "generation-loop": GENERATION_LOOP,
        "provenance-tracker": PROVENANCE_TRACKER,
        "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
        "license-scanner": LICENSE_SCANNER,
        "secret-scanner": SECRET_SCANNER,
        "provenance-writer": PROVENANCE_WRITER,
        "spec-reviewer": SPEC_REVIEWER,
    }
    for slug, body in modules.items():
        module_name = slug.replace("-", "_")
        _write(repo_root / "gen" / slug / (module_name + ".py"), header + PRELUDE + body)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    (repo_root / "specs" / "components" / "foo" / "acceptance").mkdir(parents=True, exist_ok=True)


def read_calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_main(repo_root, capsys, extra=None):
    argv = ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    if extra:
        argv = argv + extra
    capsys.readouterr()
    code = component_gate_runner.main(argv)
    out = capsys.readouterr().out
    return code, out


def test_miss_passed_attempt_text_output(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, hit=False)
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:4] == [
        "comp-foo: passed",
        "attempt 1: passed",
        "license_scan blocked: false",
        "secret_scan flagged: false",
    ]
    assert "run_attempts" in read_calls(log_path)


def test_short_circuiting_hit_text_output(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, hit=True, secret_flagged=True)
    code, out = run_main(repo_root, capsys)
    assert code == 0
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: provenance hit",
        "license_scan blocked: false",
        "secret_scan flagged: true",
    ]
    assert "check_provenance" in read_calls(log_path)
    assert "run_attempts" not in read_calls(log_path)


def test_spec_contradiction_text_output(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(
        repo_root, log_path, hit=False,
        contradictions=[{"criterion_id": "AC-FOO-001", "missing": "two vs three"}],
    )
    code, out = run_main(repo_root, capsys)
    assert code == 1
    lines = out.splitlines()
    assert lines[:3] == [
        "comp-foo: spec_contradiction",
        "license_scan blocked: null",
        "secret_scan flagged: null",
    ]
    assert "open_contradictions" in read_calls(log_path)


def test_json_format_is_one_line(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    build_repo(repo_root, log_path, hit=False)
    code, out = run_main(repo_root, capsys, extra=["--format=json"])
    lines = out.splitlines()
    assert len(lines) == 1
    assert out.rstrip("\n") == lines[0]
    json.loads(lines[0])