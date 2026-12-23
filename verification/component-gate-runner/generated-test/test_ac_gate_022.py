# hotdocs-criterion: sha256:607841649e0fcb1d6acdb0cffc9261a5d19fadba13998bf0b55edeaf94ba3772
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def make_report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "pass" if overall == "pass" else "fail",
            }
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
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
        "overall": overall,
    }


LICENSE = {
    "component_id": "comp-foo",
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

SECRET = {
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


def miss_result(reason, code_changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": list(code_changes),
    }


def hit_result():
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_report("pass"),
        "license_scan": dict(LICENSE),
        "secret_scan": dict(SECRET),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


PROVENANCE_CHECKER = '''
class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:" + "a" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
        self.gate_versions = {
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@5.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }
        self.assets = []
        self.drivers = []

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    return None

def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return _Key()

def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)
    return _cfg()["check"]

def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id, repo_root)
    return {"hit": False, "sealed": False, "reason": "not_sealed", "verification_report": None,
            "license_scan": None, "secret_scan": None, "owners": None, "source_hash": None,
            "written_at": None}
'''

SPEC_BUNDLE_ASSEMBLER = '''
class PreconditionFailure(Exception):
    pass

def assemble(component_id, repo_root, mode="cold"):
    _log("assemble", component_id, repo_root, mode)
    raise AssertionError("generation called")

def assemble_criterion(component_id, criterion_id, repo_root):
    _log("assemble_criterion", component_id, criterion_id, repo_root)
    raise AssertionError("assemble_criterion called")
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
    _log("make_closures", model, seed, repo_root)
    def test_author(bundle):
        return {"model_call_error": None, "file": None}
    def judge(bundle):
        return {"result": "pass", "rationale": None}
    return (test_author, judge)
'''

VERIFIER = '''
GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0

def verify(component_id, repo_root, judge=None, test_author=None):
    _log("verify", component_id, repo_root)
    return _cfg()["report"]
'''

LICENSE_SCANNER = '''
def scan(component_id, repo_root):
    _log("license_scan", component_id, repo_root)
    return _cfg()["license"]

def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''

SECRET_SCANNER = '''
def scan(repo_root):
    _log("secret_scan", repo_root)
    return _cfg()["secret"]

def scan_files(paths, repo_root=None):
    _log("scan_files", paths, repo_root)
    return _cfg()["secret"]

def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"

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

PROVENANCE_TRACKER = '''
def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log("write_attempt_record", component_id, repo_root)
    return {"attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}

def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,
                    rerun_on_env_drift=False, rerun=None):
    raise AssertionError("check_readiness called")

def last_requirement_failures(component_id, repo_root):
    return []
'''

SPEC_REVIEWER = '''
def open_contradictions(component_id, repo_root):
    _log("open_contradictions", component_id, repo_root)
    return []

def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):
    raise AssertionError("check called")

def glossary_judge(model, llm_backend=None):
    def judge(term, local_text, glossary_text):
        return None
    return judge

def main(argv=None):
    return 0
'''

MODULES = {
    "provenance-checker": PROVENANCE_CHECKER,
    "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
    "generation-loop": GENERATION_LOOP,
    "verifier-orchestrator": VERIFIER,
    "license-scanner": LICENSE_SCANNER,
    "secret-scanner": SECRET_SCANNER,
    "provenance-writer": PROVENANCE_WRITER,
    "provenance-tracker": PROVENANCE_TRACKER,
    "spec-reviewer": SPEC_REVIEWER,
}


def build_repo(tmp_path, check, overall):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    cfg = tmp_path / "config.json"
    report = make_report(overall)
    cfg.write_text(json.dumps({
        "check": check,
        "report": report,
        "license": LICENSE,
        "secret": SECRET,
    }))

    header = (
        "import json\n"
        + "LOG = " + repr(str(log)) + "\n"
        + "CONFIG = " + repr(str(cfg)) + "\n"
        + "def _log(fn, *args, **kwargs):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write(json.dumps({'fn': fn, 'args': repr(args)}) + '\\n')\n"
        + "def _cfg():\n"
        + "    with open(CONFIG) as f:\n"
        + "        return json.load(f)\n"
    )
    for slug, body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (slug.replace("-", "_") + ".py")).write_text(header + body)

    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True)
    (foo / ".provenance.json").write_text(json.dumps(MANIFEST))
    (foo / "foo.py").write_text("x = 1")
    gt = repo_root / "verification" / "foo" / "generated-test"
    gt.mkdir(parents=True)
    (gt / "test_ac_foo_001.py").write_text("x = 1")
    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    return repo_root, log, report


def calls(log):
    out = []
    for line in log.read_text().splitlines():
        if line.strip():
            out.append(json.loads(line)["fn"])
    return out


def snapshot(repo_root):
    snap = {}
    for top in (repo_root / "gen" / "foo", repo_root / "verification" / "foo"):
        if top.exists():
            for p in top.rglob("*"):
                if p.is_file():
                    snap[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return snap


def assert_no_generation(log):
    names = calls(log)
    assert names.count("assemble") == 0
    assert names.count("run_attempts") == 0


def test_passing_reverification(tmp_path):
    repo_root, log, report = build_repo(
        tmp_path, miss_result("hash formula differs", []), "pass"
    )
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )
    assert field(result, "reverified") is True
    assert field(result, "blocked") is False
    assert field(result, "miss_reason") == "hash formula differs"
    assert calls(log).count("write_provenance") == 1
    assert_no_generation(log)


def test_failing_reverification(tmp_path):
    repo_root, log, report = build_repo(
        tmp_path, miss_result("hash formula differs", []), "fail"
    )
    g = snapshot(repo_root)
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_failed"
    assert field(result, "miss_reason") == "hash formula differs"
    verification = field(result, "verification")
    if not isinstance(verification, dict) and hasattr(verification, "to_dict"):
        verification = verification.to_dict()
    assert verification == report
    assert calls(log).count("write_provenance") == 0
    assert snapshot(repo_root) == g
    assert_no_generation(log)


@pytest.mark.parametrize(
    "reason,code_changes",
    [
        ("spec_bundle_hash differs", []),
        ("tests differ", ["gen/foo/foo.py"]),
        ("no manifest", []),
    ],
)
def test_refused_reverification(tmp_path, reason, code_changes):
    repo_root, log, report = build_repo(
        tmp_path, miss_result(reason, code_changes), "pass"
    )
    g = snapshot(repo_root)
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == reason
    assert field(result, "verification") is None
    names = calls(log)
    assert names.count("verify") == 0
    assert names.count("write_provenance") == 0
    assert snapshot(repo_root) == g
    assert_no_generation(log)


def test_short_circuiting_hit(tmp_path):
    repo_root, log, report = build_repo(tmp_path, hit_result(), "pass")
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", reverify_only=True
    )
    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert_no_generation(log)