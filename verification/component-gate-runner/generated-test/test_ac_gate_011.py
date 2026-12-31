# hotdocs-criterion: sha256:50389ea6b23245279d45273ba7e73b11f7a3947839208791f5675f17d9d5d503
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in result shapes (stand-in-shapes.md)
# ---------------------------------------------------------------------------

def make_V(component_id="comp-foo", **over):
    v = {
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
    v.update(over)
    return v


def make_L(component_id="comp-foo", **over):
    v = {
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
    v.update(over)
    return v


def make_S(**over):
    v = {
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
    v.update(over)
    return v


def make_key(spec_bundle_parts=None):
    return {
        "spec_bundle_hash": "sha256:k",
        "spec_bundle_parts": spec_bundle_parts
        if spec_bundle_parts is not None
        else {"spec": "sha256:s", "dependency_code": "sha256:d"},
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


def make_loop():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "surface_ok": True,
                "overall": "pass",
                "failed_requirements": [],
                "transcript_sha256": None,
                "reauthored_tests": [],
            }
        ],
        "generation_result": {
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
        },
        "verification_report": make_V(),
        "surface_report": {"ok": True, "findings": []},
    }


MANIFEST = {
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


# ---------------------------------------------------------------------------
# Stand-in modules
# ---------------------------------------------------------------------------

PRELUDE = '''
import json
import pathlib
import dataclasses


def _j(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, pathlib.PurePath):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _j(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_j(x) for x in v]
    if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
        try:
            return _j(v.to_dict())
        except Exception:
            pass
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: _j(getattr(v, f.name)) for f in dataclasses.fields(v)}
    if hasattr(v, "keys") and hasattr(v, "__getitem__"):
        try:
            return {str(k): _j(v[k]) for k in v.keys()}
        except Exception:
            pass
    if hasattr(v, "__dict__"):
        return {k: _j(x) for k, x in vars(v).items()
                if not k.startswith("_") and not callable(x)}
    return repr(v)


def _cfg():
    with open(_CFG, encoding="utf-8") as fh:
        return json.load(fh)


def _log(entry):
    with open(_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_j(entry)) + "\\n")
'''


PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    _log({"fn": "current_sealed_key", "component_id": component_id, "repo_root": str(repo_root)})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"fn": "current_provenance_key", "component_id": component_id, "repo_root": str(repo_root)})
    return _cfg()["key"]


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({"fn": "check_provenance", "component_id": component_id,
          "spec_bundle_hash": spec_bundle_hash, "gate_versions": gate_versions,
          "repo_root": str(repo_root), "spec_bundle_parts": spec_bundle_parts})
    return _cfg()["check"]


def check_sealed_provenance(component_id, repo_root):
    _log({"fn": "check_sealed_provenance", "component_id": component_id, "repo_root": str(repo_root)})
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None,
            "source_hash": None, "written_at": None}
'''


SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log({"fn": "assemble", "component_id": component_id, "repo_root": str(repo_root), "mode": mode})
    return {"component_id": component_id, "spec_bundle_hash": "sha256:k", "spec": "",
            "interface": "", "constraints": "", "dependency_interfaces": {},
            "dependency_context": {}, "dependency_usage": {}, "vars": {}, "glossary": "",
            "hint_code": None,
            "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
            "indirect_code": {}, "testing_hash": "sha256:e"}


def assemble_criterion(component_id, criterion_id, repo_root):
    _log({"fn": "assemble_criterion", "component_id": component_id, "criterion_id": criterion_id})
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "",
            "criterion_text": "", "requirement_text": "", "interface": "", "glossary": "",
            "dependency_interfaces": {}, "testing": "", "fixtures": {}}


def criterion_headers(component_id, repo_root):
    _log({"fn": "criterion_headers", "component_id": component_id, "repo_root": str(repo_root)})
    return {}
'''


GENERATION_LOOP = '''
RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def make_closures(model, seed, repo_root, llm_backend=None):
    _log({"fn": "make_closures", "model": model, "seed": seed, "repo_root": str(repo_root)})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    test_author._standin_tag = "TEST_AUTHOR"
    judge._standin_tag = "JUDGE"
    return (test_author, judge)


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log({"fn": "run_attempts", "component_id": component_id, "repo_root": str(repo_root),
          "model": model, "mode": mode, "max_attempts": max_attempts})
    return _cfg()["loop"]
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log({"fn": "write_attempt_record", "component_id": component_id})
    return {"attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": _j(generation_result), "verification": _j(verification_report)}


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    _log({"fn": "check_readiness"})
    return {"scope": "whole-corpus", "ready": True, "components": {}, "capabilities": {},
            "secret_scan": None, "not_ready_reasons": [], "notes": []}


def last_requirement_failures(component_id, repo_root):
    _log({"fn": "last_requirement_failures"})
    return []
'''


VERIFIER_ORCHESTRATOR = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    _log({"fn": "verify", "component_id": component_id, "repo_root": str(repo_root),
          "judge": getattr(judge, "_standin_tag", None) if judge is not None else None,
          "test_author": getattr(test_author, "_standin_tag", None) if test_author is not None else None,
          "mutate": mutate})
    return _cfg()["verify"]
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log({"fn": "license_scan", "component_id": component_id, "repo_root": str(repo_root)})
    return _cfg()["license"]


def gate_version(repo_root):
    return "ls@1"
'''


SECRET_SCANNER = '''

def scan(repo_root):
    _log({"fn": "secret_scan", "repo_root": str(repo_root)})
    return _cfg()["secret"]


def scan_files(paths, repo_root=None):
    _log({"fn": "secret_scan_files"})
    return _cfg()["secret"]


def gate_version(repo_root):
    return "ss@1"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


PROVENANCE_WRITER = '''

def write_provenance(component_id, inputs, repo_root):
    _log({"fn": "write_provenance", "component_id": component_id,
          "repo_root": str(repo_root), "inputs": inputs})
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log({"fn": "write_sealed_provenance", "component_id": component_id, "inputs": inputs})
    return None


def code_files(component_id, repo_root):
    return {}
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log({"fn": "open_contradictions", "component_id": component_id, "repo_root": str(repo_root)})
    return []


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    _log({"fn": "check"})
    return {"targets": list(targets), "criteria_checked": [], "findings": [], "gaps": [],
            "writable": {}, "lint_findings": [], "proposals": [], "cached": [], "degraded": False}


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


class Env:
    def __init__(self, tmp_path):
        self.repo_root = tmp_path / "repo"
        self.ctl = tmp_path / "ctl"
        self.repo_root.mkdir()
        self.ctl.mkdir()
        self.cfg_path = self.ctl / "config.json"
        self.log_path = self.ctl / "calls.jsonl"
        header = (
            "_CFG = " + repr(str(self.cfg_path)) + "\n"
            + "_LOG = " + repr(str(self.log_path)) + "\n"
        )
        for (slug, module), body in STANDINS.items():
            d = self.repo_root / "gen" / slug
            d.mkdir(parents=True, exist_ok=True)
            (d / (module + ".py")).write_text(header + PRELUDE + body, encoding="utf-8")
        # The committed manifest.
        foo = self.repo_root / "gen" / "foo"
        foo.mkdir(parents=True, exist_ok=True)
        (foo / ".provenance.json").write_text(json.dumps(MANIFEST), encoding="utf-8")

    def configure(self, cfg):
        self.cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

    def calls(self):
        if not self.log_path.exists():
            return []
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def run(self):
        return component_gate_runner.run_component_gates("comp-foo", self.repo_root, "m")


def base_cfg(reason="environment differs", verify=None, license=None, secret=None,
             key_parts=None, loop=None):
    return {
        "key": make_key(key_parts),
        "check": make_miss(reason),
        "verify": verify if verify is not None else make_V(overall="pass"),
        "license": license if license is not None else make_L(blocked=False),
        "secret": secret if secret is not None else make_S(flagged=False),
        "loop": loop if loop is not None else make_loop(),
    }


def names(calls):
    return [c["fn"] for c in calls]


def after_check(calls):
    ns = names(calls)
    assert "check_provenance" in ns, ns
    idx = ns.index("check_provenance")
    return ns[idx + 1:]


# ---------------------------------------------------------------------------
# Scenario 1
# ---------------------------------------------------------------------------

def test_environment_differs_passing_reverification_writes_provenance(tmp_path):
    env = Env(tmp_path)
    cfg = base_cfg()
    env.configure(cfg)

    result = env.run()
    calls = env.calls()
    ns = names(calls)

    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert len(verify_calls) == 1, ns
    vc = verify_calls[0]
    assert vc["component_id"] == "comp-foo"
    assert vc["repo_root"] == str(env.repo_root)
    assert vc["judge"] == "JUDGE"
    assert vc["test_author"] == "TEST_AUTHOR"
    assert "make_closures" in ns
    assert ns.index("make_closures") < ns.index("verify")

    assert "assemble" not in ns, ns
    assert "run_attempts" not in ns, ns
    assert "write_attempt_record" not in ns, ns

    wp = [i for i, c in enumerate(calls) if c["fn"] == "write_provenance"]
    assert len(wp) == 1, ns
    wp_i = wp[0]
    lic_i = [i for i, c in enumerate(calls) if c["fn"] == "license_scan"]
    sec_i = [i for i, c in enumerate(calls) if c["fn"] == "secret_scan"]
    assert lic_i and sec_i, ns
    assert max(lic_i) < wp_i and max(sec_i) < wp_i, ns

    entry = calls[wp_i]
    assert entry["component_id"] == "comp-foo"
    inputs = entry["inputs"]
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
    assert field(result, "attempts") == []
    assert field(result, "verification") == cfg["verify"]


# ---------------------------------------------------------------------------
# Scenario 2
# ---------------------------------------------------------------------------

def test_flagged_secret_scan_is_not_consulted(tmp_path):
    env = Env(tmp_path)
    env.configure(base_cfg(secret=make_S(flagged=True, matches=[
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/foo.py", "line": 1}
    ])))

    result = env.run()
    ns = names(env.calls())

    assert field(result, "reverified") is True
    assert "run_attempts" not in ns, ns


# ---------------------------------------------------------------------------
# Scenario 3
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "verify_overall,license_blocked",
    [("fail", False), ("pass", True)],
    ids=["verify_fails", "license_blocked"],
)
def test_failing_reverification_proceeds_as_a_miss(tmp_path, verify_overall, license_blocked):
    env = Env(tmp_path)
    loop = make_loop()
    cfg = base_cfg(
        verify=make_V(overall=verify_overall),
        license=make_L(blocked=license_blocked),
        loop=loop,
    )
    env.configure(cfg)

    result = env.run()
    calls = env.calls()

    assert after_check(calls) == [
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
    wp = [c for c in calls if c["fn"] == "write_provenance"]
    assert len(wp) == 1
    assert wp[0]["inputs"]["generation_result"] == loop["generation_result"]
    assert field(result, "reverified") is False


# ---------------------------------------------------------------------------
# Scenario 4
# ---------------------------------------------------------------------------

def test_dependency_code_differs_is_reverified(tmp_path):
    env = Env(tmp_path)
    parts = {"spec": "s", "dependency_code": "d"}
    env.configure(base_cfg(reason="dependency code differs", key_parts=parts))

    result = env.run()
    calls = env.calls()
    ns = names(calls)

    assert field(result, "reverified") is True
    assert "run_attempts" not in ns, ns
    wp = [c for c in calls if c["fn"] == "write_provenance"]
    assert len(wp) == 1, ns
    assert wp[0]["inputs"]["spec_bundle_parts"] == {"spec": "s", "dependency_code": "d"}


# ---------------------------------------------------------------------------
# Scenario 5
# ---------------------------------------------------------------------------

def test_spec_bundle_hash_differs_is_reverified(tmp_path):
    env = Env(tmp_path)
    env.configure(base_cfg(reason="spec_bundle_hash differs"))

    result = env.run()
    ns = names(env.calls())

    assert ns.count("verify") == 1, ns
    assert "run_attempts" not in ns, ns
    assert field(result, "reverified") is True


# ---------------------------------------------------------------------------
# Scenario 6
# ---------------------------------------------------------------------------

def test_assets_differ_is_not_reverified(tmp_path):
    env = Env(tmp_path)
    env.configure(base_cfg(reason="assets differ"))

    result = env.run()
    ns = names(env.calls())

    assert "verify" not in ns, ns
    assert ns.count("run_attempts") == 1, ns
    assert field(result, "reverified") is False