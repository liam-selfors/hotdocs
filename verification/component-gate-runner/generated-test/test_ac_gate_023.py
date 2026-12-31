# hotdocs-criterion: sha256:93bf980f43b85cd3847281d3076d1d66b6c5af1821e368cdbef5c161463772bd
import json
from pathlib import Path

import pytest

import component_gate_runner


HEADER_BODY = '''
import json


def _s(value):
    try:
        return str(value)
    except Exception:
        return repr(value)


def _log(name, *args, **kwargs):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "call": name,
            "args": [_s(a) for a in args],
            "kwargs": {k: _s(v) for k, v in kwargs.items()},
        }) + "\\n")


def _v(cid):
    return {
        "component_id": cid,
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


def _l(cid):
    return {
        "component_id": cid,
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


def _ss():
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


PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return {
        "spec_bundle_hash": "sha256:h",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def _miss(reason):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)
    if component_id == "comp-foo":
        return {
            "hit": True,
            "reason": None,
            "verification_report": _v(component_id),
            "license_scan": _l(component_id),
            "secret_scan": _ss(),
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
            "notes": [],
        }
    if component_id == "comp-bar":
        return _miss("hash formula differs")
    if component_id == "comp-baz":
        return _miss("spec_bundle_hash differs")
    return _miss("no manifest")


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id, repo_root)
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": "pass"},
        "license_scan": None,
        "secret_scan": None,
        "owners": ["pipeline-team"],
        "source_hash": "sha256:k",
        "written_at": "2026-01-01T00:00:00Z",
    }


def main(argv=None):
    return 0
'''


SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id, repo_root, mode)
    raise AssertionError("generation called")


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
    _log("run_attempts", component_id, repo_root, model)
    raise AssertionError("generation called")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model, seed, repo_root, llm_backend)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id, repo_root, mutate=mutate)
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

def scan(repo_root):
    _log("secret_scan", repo_root)
    return _ss()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths, repo_root)
    result = _ss()
    result["scope"] = "precommit"
    return result


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}


def main(argv=None):
    return 0
'''


PROVENANCE_WRITER = '''

class InvalidSealedInputError(Exception):
    pass


class MissingInputError(Exception):
    pass


def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id, repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id, repo_root)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id, repo_root)
    return {}


def main(argv=None):
    return 0
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id, spec_bundle_hash, repo_root)
    return {
        "attempt_id": "2026-01-01T00:00:00Z-a1b2c3",
        "component_id": component_id,
        "timestamp": "2026-01-01T00:00:00Z",
        "spec_bundle_hash": spec_bundle_hash,
        "generation": None,
        "verification": None,
    }


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
                    *, rerun_on_env_drift=False, rerun=None):
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
        "notes": [],
    }


def last_requirement_failures(component_id, repo_root):
    return []


def main(argv=None):
    return 0
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id, repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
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


def _component_md(slug, title):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )


@pytest.fixture
def repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    for slug, title in (("foo", "Foo"), ("bar", "Bar"), ("baz", "Baz")):
        d = repo_root / "specs" / "components" / slug
        d.mkdir(parents=True)
        (d / "component.md").write_text(_component_md(slug, title), encoding="utf-8")

    header = "LOG = " + repr(str(log)) + "\n" + HEADER_BODY
    for (slug, module), body in STAND_INS.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(header + body, encoding="utf-8")

    # gen/bar/ is created by the test: no stand-in creates it.
    bar_dir = repo_root / "gen" / "bar"
    bar_dir.mkdir(parents=True, exist_ok=True)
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
    (bar_dir / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")

    return repo_root, log


def _calls(log):
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _call_names(log):
    return [c["call"] for c in _calls(log)]


def _assert_no_generation(log):
    names = _call_names(log)
    assert "assemble" not in names, names
    assert "run_attempts" not in names, names


def _assert_in_order(lines, expected):
    pos = -1
    for e in expected:
        idx = None
        for i in range(pos + 1, len(lines)):
            if lines[i] == e:
                idx = i
                break
        assert idx is not None, "line " + repr(e) + " not found in order in " + repr(lines)
        pos = idx


def test_reverify_only_named_components(repo, capsys):
    repo_root, log = repo
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar", "comp-baz",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert code == 1, out
    _assert_in_order(lines, [
        "comp-bar: reverified",
        "comp-baz: reverify_refused",
        "miss: spec_bundle_hash differs",
        "run hotdocs generate comp-baz to regenerate it",
    ])
    _assert_no_generation(log)


def test_reverify_only_all_stale(repo, capsys):
    repo_root, log = repo
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "--all-stale",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    lines = [ln for ln in out.splitlines()]
    assert code == 1, out
    assert not any(ln.startswith("comp-foo:") for ln in lines), lines
    non_empty = [ln for ln in lines if ln.strip() != ""]
    assert non_empty, out
    assert lines[-1] == "reverify-only: 1 reverified, 1 blocked, 1 current", lines
    _assert_no_generation(log)


def test_reverify_only_single_passing(repo, capsys):
    repo_root, log = repo
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "--reverify-only", "comp-bar",
        "--model=m", "--repo-root=" + str(repo_root),
    ])
    out = capsys.readouterr().out
    assert code == 0, out
    _assert_no_generation(log)


@pytest.mark.parametrize("args", [
    ["generate", "comp-bar"],
    ["generate", "comp-bar", "comp-baz", "--model=m"],
    ["generate", "--all-stale", "--model=m"],
    ["generate", "--reverify-only", "--model=m"],
    ["generate", "--reverify-only", "--all-stale", "comp-bar", "--model=m"],
    ["generate", "--reverify-only", "comp-bar", "--max-attempts=2", "--model=m"],
])
def test_usage_errors(repo, capsys, args):
    repo_root, log = repo
    log.write_text("", encoding="utf-8")
    capsys.readouterr()
    code = component_gate_runner.main(list(args) + ["--repo-root=" + str(repo_root)])
    captured = capsys.readouterr()
    assert code == 2, (args, captured.out, captured.err)
    names = _call_names(log)
    assert "check_provenance" not in names, (args, names)