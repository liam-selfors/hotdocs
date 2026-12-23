# hotdocs-criterion: sha256:285d6ebb6be21eb60e52de1010732cc8a1e3db2919f68b5cd2599cba0050cb79
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_BODY = '''

def _log(name, *args):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(name + " " + json.dumps([repr(a) for a in args]) + "\\n")


def _report(component_id):
    return {
        "component_id": component_id,
        "criteria": [
            {"id": "AC-X-001", "covers": "R-X-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-X-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "d" * 64,
                    "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
    }


def _license(component_id):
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
        self.spec_bundle_hash = "sha256:" + "a" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "b" * 64,
                                  "dependency_code": "sha256:" + "c" * 64}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = [{"kind": "python", "path": ".", "definition_sha256": None,
                        "adapter_sha256": "sha256:" + "d" * 64,
                        "versions": {"python": "3.12.4"}, "lockfile_sha256": None}]
        self.drivers = []


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id)
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id)
    result = {
        "hit": False,
        "reason": None,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    if component_id == "comp-foo":
        result["hit"] = True
        result["verification_report"] = _report(component_id)
        result["license_scan"] = _license(component_id)
        result["secret_scan"] = _secret()
    elif component_id == "comp-bar":
        result["reason"] = "hash formula differs"
    else:
        result["reason"] = "spec_bundle_hash differs"
    return result


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id)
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
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts", component_id)
    raise AssertionError("generation called")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": ""}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-000000",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": {},
        "verification": None,
    }
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id)
    return _report(component_id)
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id)
    return _license(component_id)


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''


SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan")
    return _secret()


def scan_files(paths, repo_root=None):
    return _secret()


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
    _log("write_provenance", component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id)
    return None


def code_files(component_id, repo_root):
    return {}
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    return {}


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


def _component_md(slug):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + slug.capitalize() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n\n"
        + "# " + slug.capitalize() + "\n\n"
        + "## Purpose\n\nA fixture component.\n"
    )


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    common = "import json\nLOG = " + repr(str(log)) + "\n" + COMMON_BODY
    for (slug, module), body in STANDINS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(common + body, encoding="utf-8")

    for slug in ("foo", "bar", "baz"):
        d = repo_root / "specs" / "components" / slug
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
    mdir = repo_root / "gen" / "bar"
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    return repo_root, log


def _calls(log):
    names = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            names.append(line.split(" ", 1)[0])
    return names


def _assert_in_order(lines, expected):
    pos = -1
    for item in expected:
        found = None
        for i in range(pos + 1, len(lines)):
            if lines[i] == item:
                found = i
                break
        assert found is not None, (item, lines)
        pos = found


def test_reverify_only_named_components(env, capsys):
    repo_root, log = env
    rc = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar", "comp-baz",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    lines = [l.rstrip() for l in out.splitlines()]
    assert rc == 1, out
    _assert_in_order(lines, [
        "comp-bar: reverified",
        "comp-baz: reverify_refused",
        "miss: spec_bundle_hash differs",
        "run hotdocs generate comp-baz to regenerate it",
    ])
    calls = _calls(log)
    assert "assemble" not in calls
    assert "run_attempts" not in calls


def test_reverify_only_all_stale(env, capsys):
    repo_root, log = env
    rc = component_gate_runner.main([
        "generate", "--reverify-only", "--all-stale", "--model=m",
        "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    lines = [l.rstrip() for l in out.splitlines() if l.strip()]
    assert rc == 1, out
    assert not any(l.startswith("comp-foo:") for l in lines), lines
    assert lines, out
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 1 current", lines
    calls = _calls(log)
    assert "assemble" not in calls
    assert "run_attempts" not in calls


def test_reverify_only_single_passing(env, capsys):
    repo_root, log = env
    rc = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar", "--model=m",
        "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    assert rc == 0, out
    calls = _calls(log)
    assert "assemble" not in calls
    assert "run_attempts" not in calls


@pytest.mark.parametrize("argv", [
    ["generate", "comp-bar", "comp-baz", "--model=m"],
    ["generate", "--all-stale", "--model=m"],
    ["generate", "--reverify-only", "--model=m"],
    ["generate", "--reverify-only", "--all-stale", "comp-bar", "--model=m"],
    ["generate", "--reverify-only", "comp-bar", "--max-attempts=2", "--model=m"],
])
def test_usage_errors_before_any_check(env, capsys, argv):
    repo_root, log = env
    rc = component_gate_runner.main(list(argv) + ["--repo-root=" + str(repo_root)])
    capsys.readouterr()
    assert rc == 2
    assert "check_provenance" not in _calls(log)