# hotdocs-criterion: sha256:57bca8862ceb12e5618b2d13f228e059ac96176d68b03e094cb823352586b527
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE_BODY = '''
def _cp(x):
    return json.loads(json.dumps(x))


def _conv(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, PurePath):
        return str(v)
    if isinstance(v, dict):
        return dict((str(k), _conv(x)) for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return [_conv(x) for x in v]
    if callable(v):
        return "<callable:" + str(getattr(v, "_marker", "unknown")) + ">"
    if hasattr(v, "to_dict"):
        return _conv(v.to_dict())
    if hasattr(v, "__dict__"):
        return dict((k, _conv(x)) for k, x in vars(v).items() if not k.startswith("_"))
    return repr(v)


def _log(name, **kw):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"name": name, "args": _conv(kw)}) + "\\n")
'''


PROVENANCE_CHECKER = '''
class _Obj:
    def __init__(self, d):
        self.__dict__.update(d)

    def __getitem__(self, k):
        return self.__dict__[k]

    def get(self, k, default=None):
        return self.__dict__.get(k, default)


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id=component_id, repo_root=repo_root)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id=component_id, repo_root=repo_root)
    return _Obj(_cp(CFG["key"]))


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id=component_id, spec_bundle_hash=spec_bundle_hash,
         gate_versions=gate_versions, repo_root=repo_root, spec_bundle_parts=spec_bundle_parts)
    return _cp(CFG["check"])


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id=component_id, repo_root=repo_root)
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None, "source_hash": None,
            "written_at": None}
'''

SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id=component_id, repo_root=repo_root)
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log("check", targets=targets, repo_root=repo_root)
    return {"targets": targets, "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge


def main(argv=None):
    return 0
'''

GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log("make_closures", model=model, seed=seed, repo_root=repo_root)

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    test_author._marker = "test_author"
    judge._marker = "judge"
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    _log("run_attempts", component_id=component_id, repo_root=repo_root, model=model)
    return _cp(CFG["loop"])
'''

VERIFIER = '''
GATE_VERSION = "v@1"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log("verify", component_id=component_id, repo_root=repo_root, judge=judge,
         test_author=test_author, mutate=mutate)
    report = _cp(CFG["verify"])
    report["component_id"] = component_id
    return report


def main(argv=None):
    return 0
'''

LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id=component_id, repo_root=repo_root)
    return _cp(CFG["license"])


def gate_version(repo_root):
    return "ls@1"
'''

SECRET_SCANNER = '''
def scan(repo_root):
    _log("secret_scan", repo_root=repo_root)
    return _cp(CFG["secret"])


def scan_files(paths, repo_root=None):
    _log("secret_scan_files", paths=paths, repo_root=repo_root)
    return _cp(CFG["secret"])


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''

ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id=component_id, repo_root=repo_root, mode=mode)
    return {"component_id": component_id, "spec_bundle_hash": CFG["key"]["spec_bundle_hash"],
            "spec": "", "interface": "", "constraints": "", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None, "spec_bundle_parts": CFG["key"]["spec_bundle_parts"],
            "indirect_code": {}, "testing_hash": "sha256:e"}


def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id=component_id, criterion_id=criterion_id)
    return {}


def criterion_headers(component_id, repo_root):
    _log("criterion_headers", component_id=component_id, repo_root=repo_root)
    return {}
'''

WRITER = '''
def write_provenance(component_id, inputs, repo_root):
    _log("write_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log("write_sealed_provenance", component_id=component_id, inputs=inputs, repo_root=repo_root)
    return None


def code_files(component_id, repo_root):
    return {}
'''

TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id=component_id, spec_bundle_hash=spec_bundle_hash)
    return {"attempt_id": "2026-01-01T00:00:00Z-a", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": _conv(generation_result), "verification": _conv(verification_report)}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    return []
'''

MODULES = [
    ("provenance-checker", "provenance_checker", PROVENANCE_CHECKER),
    ("spec-reviewer", "spec_reviewer", SPEC_REVIEWER),
    ("generation-loop", "generation_loop", GENERATION_LOOP),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER),
    ("license-scanner", "license_scanner", LICENSE_SCANNER),
    ("secret-scanner", "secret_scanner", SECRET_SCANNER),
    ("spec-bundle-assembler", "spec_bundle_assembler", ASSEMBLER),
    ("provenance-writer", "provenance_writer", WRITER),
    ("provenance-tracker", "provenance_tracker", TRACKER),
]


def make_v(overall="pass"):
    criteria = []
    if overall == "fail":
        criteria = [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
                     "result": "fail",
                     "failure_detail": {"message": "x failed", "expected": 1, "actual": 2},
                     "failure_origin": "implementation"}]
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {"R-FOO-001": "fail"} if overall == "fail" else {},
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


def make_l(blocked=False):
    return {
        "component_id": "comp-foo",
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


def make_s(flagged=False):
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": flagged,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_key(parts=None):
    return {
        "spec_bundle_hash": "sha256:k",
        "spec_bundle_parts": parts if parts is not None else {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "assets": [],
        "drivers": [],
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }


def make_miss(reason):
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


def make_gen_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def make_loop():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": make_gen_result(),
        "verification_report": make_v("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {"mode": "agentic", "generator_version": "g@1", "transcript_sha256": None,
                   "turns": 4, "tool_calls": 7, "isolation": "seatbelt"},
}


def base_cfg():
    return {
        "key": make_key(),
        "check": make_miss("environment differs"),
        "verify": make_v("pass"),
        "license": make_l(False),
        "secret": make_s(False),
        "loop": make_loop(),
    }


def setup_repo(tmp_path, cfg):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    prelude = (
        "import json\n"
        "from pathlib import PurePath\n"
        "LOG = " + repr(str(log)) + "\n"
        "CFG = json.loads(" + repr(json.dumps(cfg)) + ")\n"
        + PRELUDE_BODY
    )
    for slug, module, body in MODULES:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(prelude + "\n" + body, encoding="utf-8")
    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True)
    (foo / ".provenance.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def names_of(entries):
    return [e["name"] for e in entries]


def calls(entries, name):
    return [e for e in entries if e["name"] == name]


def run(tmp_path, cfg):
    repo_root, log = setup_repo(tmp_path, cfg)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    return repo_root, result, read_log(log)


def test_environment_differs_reverifies_and_writes_provenance(tmp_path):
    cfg = base_cfg()
    repo_root, result, entries = run(tmp_path, cfg)
    names = names_of(entries)

    verifies = calls(entries, "verify")
    assert len(verifies) == 1
    va = verifies[0]["args"]
    assert va["component_id"] == "comp-foo"
    assert va["repo_root"] == str(repo_root)
    assert va["judge"] == "<callable:judge>"
    assert va["test_author"] == "<callable:test_author>"
    assert len(calls(entries, "make_closures")) >= 1

    assert calls(entries, "assemble") == []
    assert calls(entries, "run_attempts") == []
    assert calls(entries, "write_attempt_record") == []

    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    wi = names.index("write_provenance")
    assert "license_scan" in names and "secret_scan" in names
    assert wi > names.index("license_scan")
    assert wi > names.index("secret_scan")

    inputs = writes[0]["args"]["inputs"]
    assert inputs["verification_report"] == cfg["verify"]
    assert inputs["license_scan_result"] == cfg["license"]
    assert inputs["secret_scan_result"] == cfg["secret"]
    assert inputs["attempts"] == 2
    assert inputs["attempt_history"] == [{"number": 1, "outcome": "passed"}]
    assert inputs["provenance_hit"] is False
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    gen = inputs["generation_result"]
    assert gen["files"] == {}
    assert gen["spec_bundle_hash"] == "sha256:k"
    assert gen["model"] == "m0"
    assert gen["prompt_version"] == "v9"
    assert gen["mode"] == "agentic"
    assert gen["turns"] == 4
    assert gen["tool_calls"] == 7
    assert gen["isolation"] == "seatbelt"

    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert list(field(result, "attempts")) == []
    assert field(result, "verification") == cfg["verify"]


def test_flagged_secret_scan_still_reverifies(tmp_path):
    cfg = base_cfg()
    cfg["secret"] = make_s(True)
    repo_root, result, entries = run(tmp_path, cfg)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []


def test_failed_reverification_proceeds_as_miss(tmp_path):
    cfg = base_cfg()
    cfg["verify"] = make_v("fail")
    cfg["license"] = make_l(True)
    cfg["loop"] = make_loop()
    repo_root, result, entries = run(tmp_path, cfg)
    names = names_of(entries)
    assert "check_provenance" in names
    after = names[names.index("check_provenance") + 1:]
    assert after == [
        "open_contradictions",
        "make_closures",
        "verify",
        "license_scan",
        "secret_scan",
        "assemble",
        "run_attempts",
        "license_scan",
        "secret_scan",
        "write_provenance",
    ]
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["args"]["inputs"]["generation_result"] == cfg["loop"]["generation_result"]
    assert field(result, "reverified") is False


def test_dependency_code_differs_reverifies_with_key_parts(tmp_path):
    cfg = base_cfg()
    cfg["check"] = make_miss("dependency code differs")
    cfg["key"] = make_key({"spec": "s", "dependency_code": "d"})
    repo_root, result, entries = run(tmp_path, cfg)
    assert field(result, "reverified") is True
    assert calls(entries, "run_attempts") == []
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["args"]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


def test_spec_bundle_hash_differs_reverifies(tmp_path):
    cfg = base_cfg()
    cfg["check"] = make_miss("spec_bundle_hash differs")
    repo_root, result, entries = run(tmp_path, cfg)
    assert len(calls(entries, "verify")) == 1
    assert calls(entries, "run_attempts") == []
    assert field(result, "reverified") is True


def test_assets_differ_is_not_reverified(tmp_path):
    cfg = base_cfg()
    cfg["check"] = make_miss("assets differ")
    repo_root, result, entries = run(tmp_path, cfg)
    assert calls(entries, "verify") == []
    assert len(calls(entries, "run_attempts")) == 1
    assert field(result, "reverified") is False