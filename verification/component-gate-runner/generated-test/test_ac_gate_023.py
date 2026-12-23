# hotdocs-criterion: sha256:ab01c69d8ddf970e008da2373dc9cd97bd471186d1236dca7b9e7a507c832a47
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


HEADER_TEMPLATE = (
    "import json\n"
    "\n"
    "def _log(*parts):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps([str(p) for p in parts]) + '\\n')\n"
    "\n"
)


def _header(log_path):
    return "LOG = " + repr(str(log_path)) + "\n" + HEADER_TEMPLATE


PROVENANCE_CHECKER = '''
class _Key:
    def __init__(self, component_id):
        self.spec_bundle_hash = "sha256:" + "ab" * 32
        self.spec_bundle_parts = {"spec": "sha256:" + "cd" * 32, "dependency_code": "sha256:" + "ef" * 32}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:" + "11" * 32,
                        "versions": {"python": "3.12.4"}, "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id)
    return _Key(component_id)


def _report(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id)
    if component_id == "comp-foo":
        return {
            "hit": True,
            "reason": None,
            "verification_report": _report(component_id),
            "license_scan": {
                "component_id": component_id,
                "gate_version": "license_scanner@4.0.0-no-reference-corpus",
                "evaluated": False, "reason": "no-reference-corpus",
                "similarity_score": None, "block_threshold": None,
                "blocked": False, "matches": [], "notified": False,
                "notification_delivery_error": None, "cache_hit": False,
            },
            "secret_scan": {
                "scope": "full", "gate_version": "secret_scanner@0.0.0",
                "flagged": False, "matches": [], "allowed": [], "digests": [],
                "unused_allowlist_entries": [], "notified": False,
                "notification_delivery_error": None, "cache_hit": False,
            },
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
        }
    if component_id == "comp-bar":
        reason = "hash formula differs"
    else:
        reason = "spec_bundle_hash differs"
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id)
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id)
    raise AssertionError("generation called")


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id)
    raise AssertionError("generation called")
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id)
    raise AssertionError("generation called")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''

VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id)
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }
'''

LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id)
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
        "gate_version": "secret_scanner@0.0.0",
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
    _log("secret_scan", "repo")
    return _result("full")


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", "repo")
    return _result("precommit")


def gate_version(repo_root):
    return "secret_scanner@0.0.0"


class AllowlistInvalidError(Exception):
    pass


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

PROVENANCE_WRITER = '''
class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id)
    return None


def code_files(component_id, repo_root):
    return {}
'''

PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": []}


def last_requirement_failures(component_id, repo_root):
    return []
'''

SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

FAKES = {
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


def _component_md(slug):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )


def _build_repo(root):
    root.mkdir(parents=True, exist_ok=True)
    log = root / "calls.log"
    log.write_text("", encoding="utf-8")
    for (slug, module), body in FAKES.items():
        d = root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(_header(log) + body, encoding="utf-8")
    for slug in ("foo", "bar", "baz"):
        d = root / "specs" / "components" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "component.md").write_text(_component_md(slug), encoding="utf-8")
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
    (root / "gen" / "bar").mkdir(parents=True, exist_ok=True)
    (root / "gen" / "bar" / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")
    return log


def _calls(log):
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _names(log):
    return [c[0] for c in _calls(log)]


def _stdout_lines(text):
    return [line.rstrip() for line in text.splitlines()]


def _assert_in_order(lines, expected):
    pos = 0
    for want in expected:
        found = None
        for i in range(pos, len(lines)):
            if lines[i] == want:
                found = i
                break
        assert found is not None, "line " + repr(want) + " not found in order in " + repr(lines)
        pos = found + 1


def test_reverify_only_named_components(tmp_path, capsys):
    repo = tmp_path / "repo1"
    log = _build_repo(repo)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar", "comp-baz",
        "--model=m", "--repo-root=" + str(repo),
    ])
    out = capsys.readouterr().out
    assert code == 1
    lines = _stdout_lines(out)
    _assert_in_order(lines, [
        "comp-bar: reverified",
        "comp-baz: reverify_refused",
        "miss: spec_bundle_hash differs",
        "run hotdocs generate comp-baz to regenerate it",
    ])
    names = _names(log)
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_only_all_stale(tmp_path, capsys):
    repo = tmp_path / "repo2"
    log = _build_repo(repo)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "--all-stale",
        "--model=m", "--repo-root=" + str(repo),
    ])
    out = capsys.readouterr().out
    assert code == 1
    lines = [line for line in _stdout_lines(out) if line.strip()]
    assert not any(line.startswith("comp-foo:") for line in lines)
    assert lines, "no stdout"
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 1 current"
    names = _names(log)
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_only_single_reverifiable(tmp_path, capsys):
    repo = tmp_path / "repo3"
    log = _build_repo(repo)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar",
        "--model=m", "--repo-root=" + str(repo),
    ])
    capsys.readouterr()
    assert code == 0
    names = _names(log)
    assert "assemble" not in names
    assert "run_attempts" not in names


def test_reverify_only_usage_errors(tmp_path, capsys):
    repo = tmp_path / "repo4"
    log = _build_repo(repo)
    root_arg = "--repo-root=" + str(repo)
    cases = [
        ["generate", "comp-bar", "comp-baz", "--model=m"],
        ["generate", "--all-stale", "--model=m"],
        ["generate", "--reverify-only", "--model=m"],
        ["generate", "--reverify-only", "--all-stale", "comp-bar", "--model=m"],
        ["generate", "--reverify-only", "comp-bar", "--max-attempts=2", "--model=m"],
    ]
    for argv in cases:
        log.write_text("", encoding="utf-8")
        capsys.readouterr()
        code = component_gate_runner.main(argv + [root_arg])
        capsys.readouterr()
        assert code == 2, "argv " + repr(argv) + " returned " + repr(code)
        assert "check_provenance" not in _names(log), "argv " + repr(argv) + " called check_provenance"