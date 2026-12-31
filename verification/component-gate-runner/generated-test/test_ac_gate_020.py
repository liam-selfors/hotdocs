# hotdocs-criterion: sha256:fdb3ffd2c7018483cc938d278cc2e7c952340c0310d03351c957ad2ecf646400
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"
TEST_NAMES = ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = '''
import json
from pathlib import Path


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _log(name, **kw):
    entry = {"call": name}
    entry.update(kw)
    with open(LOG, "a") as f:
        f.write(json.dumps(entry, default=str) + "\\n")


def _cfg():
    with open(CFG) as f:
        return json.load(f)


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


PROVENANCE_CHECKER = '''
def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id)
    if _cfg().get("sealed"):
        return _Obj(
            owners=["pipeline-team"],
            source_path="pipeline/foo/",
            source_hash="sha256:k",
            verifier_version="verifier-orchestrator@2.0.0",
        )
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id)
    return _Obj(
        spec_bundle_hash="sha256:h",
        spec_bundle_parts={"spec": "sha256:s", "dependency_code": "sha256:d"},
        gate_versions={"verifier": "v@1"},
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash="sha256:e",
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id)
    if _cfg().get("mode") == "hit":
        return {
            "hit": True,
            "reason": None,
            "verification_report": _V(component_id),
            "license_scan": _L(component_id),
            "secret_scan": _S(),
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
    _log("check_sealed_provenance", component_id=component_id)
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
'''


SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, mode=mode)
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
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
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
    _log("criterion_headers", component_id=component_id)
    return {}
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    t = Path(repo_root) / "verification" / "foo" / "generated-test"
    _log(
        "run_attempts",
        component_id=component_id,
        exists_001=(t / "test_ac_foo_001.py").exists(),
        exists_002=(t / "test_ac_foo_002.py").exists(),
        exists_003=(t / "test_ac_foo_003.py").exists(),
        exists_helper=(t / "helper.py").exists(),
    )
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
        "verification_report": _V(component_id),
        "surface_report": {"ok": True, "findings": []},
    }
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


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log("check_readiness")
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
    _log("last_requirement_failures")
    return []
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id=component_id, mutate=mutate)
    return _V(component_id, _cfg().get("verify_overall", "pass"))
'''


LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id)
    return _L(component_id)


def gate_version(repo_root):
    return "ls@1"
'''


SECRET_SCANNER = '''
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


PROVENANCE_WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id)
    return None


def code_files(component_id, repo_root):
    _log("code_files", component_id=component_id)
    return {}
'''


SPEC_REVIEWER = '''
def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("spec_check")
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
    _log("open_contradictions", component_id=component_id)
    return []


def main(argv=None):
    return 0
'''


STANDINS = [
    ("provenance-checker", "provenance_checker", PROVENANCE_CHECKER),
    ("spec-bundle-assembler", "spec_bundle_assembler", SPEC_BUNDLE_ASSEMBLER),
    ("generation-loop", "generation_loop", GENERATION_LOOP),
    ("provenance-tracker", "provenance_tracker", PROVENANCE_TRACKER),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER_ORCHESTRATOR),
    ("license-scanner", "license_scanner", LICENSE_SCANNER),
    ("secret-scanner", "secret_scanner", SECRET_SCANNER),
    ("provenance-writer", "provenance_writer", PROVENANCE_WRITER),
    ("spec-reviewer", "spec_reviewer", SPEC_REVIEWER),
]


def build(tmp_path, name, cfg):
    base = tmp_path / name
    base.mkdir()
    repo_root = base / "repo"
    repo_root.mkdir()
    log = base / "calls.log"
    log.write_text("")
    cfg_path = base / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))

    header = "LOG = " + repr(str(log)) + "\n" + "CFG = " + repr(str(cfg_path)) + "\n"
    for slug, module, body in STANDINS:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(header + PRELUDE + body)

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        + "id: comp-foo\n"
        + "title: Foo\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "---\n\n"
        + "# Foo\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\n" + "Covers: R-FOO-001\n" + "Kind: generated-test\n"
    )
    (comp / "acceptance" / "AC-FOO-003.md").write_text(
        "# AC-FOO-003\n\n" + "Covers: R-FOO-003\n" + "Kind: compiled\n"
    )

    tdir = repo_root / T
    tdir.mkdir(parents=True)
    for n in TEST_NAMES:
        (tdir / n).write_text("x = 1")
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


EXPECTED_REMOVED = [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]


def test_miss_removes_tests_no_criterion_asks_for(tmp_path):
    repo_root, log = build(tmp_path, "miss", {"mode": "miss"})
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED

    runs = [c for c in read_log(log) if c["call"] == "run_attempts"]
    assert len(runs) == 1
    assert runs[0]["exists_002"] is False
    assert runs[0]["exists_003"] is False

    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert not (repo_root / T / "test_ac_foo_003.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()
    assert (repo_root / T / "helper.py").exists()


def test_short_circuiting_hit_removes_tests(tmp_path):
    repo_root, log = build(tmp_path, "hit", {"mode": "hit"})
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED
    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert not (repo_root / T / "test_ac_foo_003.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()
    assert (repo_root / T / "helper.py").exists()


def test_sealed_component_removes_nothing(tmp_path):
    repo_root, log = build(tmp_path, "sealed", {"mode": "miss", "sealed": True, "verify_overall": "pass"})
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == []
    for n in TEST_NAMES:
        assert (repo_root / T / n).exists(), n


def test_main_prints_removed_lines(tmp_path, capsys):
    repo_root, log = build(tmp_path, "cli", {"mode": "miss"})
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = out.splitlines()
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines