# hotdocs-criterion: sha256:17af3132fe4c9de8510a4e562bec6228e8dd704e9016a958da434d9606b26808
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = '''
import json


class Rec(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def _log(name, *args, **kwargs):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": name, "args": [repr(a) for a in args],
                             "kwargs": {k: repr(v) for k, v in kwargs.items()}}) + "\\n")


def _v(component_id, overall="pass", criteria=None):
    return Rec(
        component_id=component_id,
        criteria=list(criteria or []),
        requirement_results={},
        interface_drift=False,
        interface_drift_findings=[],
        mutation_score=1.0,
        mutation_error=None,
        mutation_threshold=0.8,
        mutation_mutants=10,
        mutation_killed=10,
        mutation_survivors=[],
        assets=[],
        drivers=[],
        containment="contained by the caller",
        overall=overall,
    )


def _l(component_id):
    return Rec(
        component_id=component_id,
        gate_version="ls@1",
        evaluated=False,
        reason="no-reference-corpus",
        similarity_score=None,
        block_threshold=None,
        blocked=False,
        matches=[],
        notified=False,
        notification_delivery_error=None,
        cache_hit=False,
    )


def _s():
    return Rec(
        scope="full",
        gate_version="ss@1",
        flagged=False,
        matches=[],
        allowed=[],
        digests=[],
        unused_allowlist_entries=[],
        notified=False,
        notification_delivery_error=None,
        cache_hit=False,
    )
'''

PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return Rec(
        spec_bundle_hash="sha256:h",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={"verifier": "v@1"},
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash="sha256:e",
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)
    return Rec(
        hit=False,
        reason="no manifest",
        verification_report=None,
        license_scan=None,
        secret_scan=None,
        environment_changes=[],
        environment_error=None,
        code_changes=[],
        notes=[],
    )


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
    _log("assemble_criterion", component_id, criterion_id, repo_root)
    return {
        "component_id": component_id, "criterion_id": criterion_id, "covers": "R-FOO-002",
        "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
        "dependency_interfaces": {}, "testing": "", "fixtures": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id, repo_root)
    return {}
'''

GENERATION_LOOP_TAIL = '''

def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model, seed, repo_root, llm_backend)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id, bundle, repo_root, model, mode=mode,
         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)
    criterion = {
        "id": "AC-FOO-002",
        "covers": "R-FOO-002",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": dict(FAIL_DETAIL),
    }
    report = _v(component_id, overall="fail", criteria=[criterion])
    attempt = {
        "number": 1,
        "outcome": "verification_failed",
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "fail",
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
    generation_result = Rec(
        component_id=component_id,
        spec_bundle_hash="sha256:h",
        model="m",
        prompt_version="v1",
        cache_hit=False,
        files={"foo.py": "x = 1\\n"},
        model_call_error=None,
        refused=None,
        retry_feedback=None,
        mode="single",
        transcript_sha256=None,
        turns=1,
        tool_calls=0,
        isolation=None,
    )
    return Rec(
        passed=False,
        stop_reason="max_attempts",
        attempts=[attempt],
        generation_result=generation_result,
        verification_report=report,
        surface_report={"ok": True, "findings": []},
    )


RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")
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
    return _v(component_id)
'''

LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log("license_scan", component_id, repo_root)
    return _l(component_id)


def gate_version(repo_root):
    return "ls@1"
'''

SECRET_SCANNER = '''

def scan(repo_root):
    _log("secret_scan", repo_root)
    return _s()


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths, repo_root)
    r = _s()
    r["scope"] = "precommit"
    return r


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
    return []
'''


def _write_module(repo_root, slug, body, log):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log)) + "\n" + COMMON + body
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _build_repo(tmp_path, failure_detail):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n",
        encoding="utf-8",
    )
    loop_body = "\n\nFAIL_DETAIL = " + repr(failure_detail) + "\n" + GENERATION_LOOP_TAIL
    _write_module(repo_root, "provenance-checker", PROVENANCE_CHECKER, log)
    _write_module(repo_root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER, log)
    _write_module(repo_root, "generation-loop", loop_body, log)
    _write_module(repo_root, "provenance-tracker", PROVENANCE_TRACKER, log)
    _write_module(repo_root, "verifier-orchestrator", VERIFIER_ORCHESTRATOR, log)
    _write_module(repo_root, "license-scanner", LICENSE_SCANNER, log)
    _write_module(repo_root, "secret-scanner", SECRET_SCANNER, log)
    _write_module(repo_root, "provenance-writer", PROVENANCE_WRITER, log)
    _write_module(repo_root, "spec-reviewer", SPEC_REVIEWER, log)
    return repo_root, log


def _calls(log):
    if not Path(log).is_file():
        return []
    return [json.loads(line)["call"] for line in Path(log).read_text(encoding="utf-8").splitlines() if line.strip()]


def test_failing_comparison_shows_expected_and_actual_cut_to_300(tmp_path, capsys):
    detail = {"message": "kind differs", "expected": "value_conflict", "actual": "x" * 400}
    repo_root, log = _build_repo(tmp_path, detail)

    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out

    assert "run_attempts" in _calls(log)
    assert rc == 1
    assert "AC-FOO-002: kind differs" in out
    lines = out.splitlines()
    assert "  expected: 'value_conflict'" in lines
    expected_actual = "  actual: " + repr("x" * 400)[:300]
    assert expected_actual in lines
    actual_lines = [ln for ln in lines if ln.startswith("  actual: ")]
    assert actual_lines == [expected_actual]


def test_failure_detail_with_only_message_prints_no_expected_or_actual(tmp_path, capsys):
    detail = {"message": "kind differs"}
    repo_root, log = _build_repo(tmp_path, detail)

    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()

    assert "run_attempts" in _calls(log)
    assert rc == 1
    for line in (captured.out + "\n" + captured.err).splitlines():
        assert not line.startswith("  expected:")
        assert not line.startswith("  actual:")