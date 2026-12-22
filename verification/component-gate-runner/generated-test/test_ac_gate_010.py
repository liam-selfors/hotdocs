# hotdocs-criterion: sha256:03afd09a83ce81008d3a54bf9ef4d428c653742851b71cd7b96e3a5eb0f63814
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
import json


def _log(fn, **kw):
    entry = {"fn": fn}
    entry.update(kw)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=repr) + "\\n")
'''

PROVENANCE_CHECKER = '''

class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:" + "a" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = []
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
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id)
    return {
        "hit": False, "sealed": False, "reason": "not_sealed",
        "verification_report": None, "license_scan": None, "secret_scan": None,
        "owners": None, "source_hash": None, "written_at": None,
    }
'''

SPEC_REVIEWER = '''

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check")
    return {
        "targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
        "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False,
    }


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id)
    return []


def main(argv=None):
    return 0
'''

SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, mode=mode)
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "",
        "interface": "",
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
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "",
    }
'''

GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def _report(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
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


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, mode=mode, max_attempts=max_attempts,
         max_attempts_type=type(max_attempts).__name__, mode_type=type(mode).__name__)
    generation_result = {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": model,
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "X = 1\\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": retry_feedback,
        "mode": mode,
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{
            "number": 1, "outcome": "passed", "retry_feedback": [],
            "error_category": None, "surface_ok": True, "overall": "pass",
            "failed_requirements": [], "transcript_sha256": None,
            "reauthored_tests": [],
        }],
        "generation_result": generation_result,
        "verification_report": _report(component_id),
        "surface_report": {"ok": True, "findings": []},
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
    _log("write_attempt_record", component_id=component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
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
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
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
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id)
    return {
        "component_id": component_id,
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


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''

def _result(scope):
    return {
        "scope": scope,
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


def scan(repo_root):
    _log("secret_scan")
    return _result("full")


def scan_files(paths, repo_root=None):
    _log("secret_scan_files")
    return _result("precommit")


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None


def code_files(component_id, repo_root):
    return {}
'''

FAKES = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-reviewer": SPEC_REVIEWER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "provenance-tracker": PROVENANCE_TRACKER,
    "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
}

TOML_TEXT = "[generate]\nmax_attempts = 5\nmode = \"agentic\"\n"


def build_repo(tmp_path, toml_text):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    for slug, body in FAKES.items():
        module = slug.replace("-", "_")
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        source = "LOG = " + repr(str(log)) + "\n" + COMMON + body
        (d / (module + ".py")).write_text(source, encoding="utf-8")
    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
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
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
        encoding="utf-8",
    )
    if toml_text is not None:
        (repo_root / "hotdocs.toml").write_text(toml_text, encoding="utf-8")
    return repo_root, log


def read_calls(log):
    lines = log.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def run_attempts_calls(log):
    return [c for c in read_calls(log) if c["fn"] == "run_attempts"]


def test_file_values_used_when_flags_absent(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, TOML_TEXT)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    calls = run_attempts_calls(log)
    assert len(calls) == 1, read_calls(log)
    assert calls[0]["max_attempts"] == 5
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "agentic"


def test_flags_override_file_values(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, TOML_TEXT)
    component_gate_runner.main(
        [
            "generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root),
            "--max-attempts=1", "--mode=single",
        ]
    )
    calls = run_attempts_calls(log)
    assert len(calls) == 1, read_calls(log)
    assert calls[0]["max_attempts"] == 1
    assert calls[0]["max_attempts_type"] == "int"
    assert calls[0]["mode"] == "single"


@pytest.mark.parametrize(
    "toml_text, extra",
    [
        ("[generate]\nmax_attempts = 5\nmode = \"turbo\"\n", []),
        (TOML_TEXT, ["--max-attempts=0"]),
        (TOML_TEXT, ["--mode=turbo"]),
    ],
    ids=["file-mode-turbo", "flag-max-attempts-0", "flag-mode-turbo"],
)
def test_invalid_values_are_usage_errors(tmp_path, capsys, toml_text, extra):
    repo_root, log = build_repo(tmp_path, toml_text)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)] + extra
    )
    captured = capsys.readouterr()
    assert rc == 2
    err_lines = captured.err.splitlines()
    assert err_lines, "nothing printed to stderr"
    assert err_lines[0].startswith("usage error: "), captured.err
    assert run_attempts_calls(log) == []