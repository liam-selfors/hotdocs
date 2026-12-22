# hotdocs-criterion: sha256:57d5583f517841b53bc9719748fbfa9ac064e80fb551c471a1eb2b74c6f327b0
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"
TEST_NAMES = ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


COMMON_BODY = '''

def _log(entry):
    with open(LOG, "a") as f:
        f.write(json.dumps(entry))
        f.write(chr(10))


def _report():
    return {
        "component_id": "comp-foo",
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


def _license():
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.1,
        "block_threshold": 0.7,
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


def _hash(c):
    return "sha256:" + c * 64
'''


PROVENANCE_CHECKER = '''

def current_sealed_key(component_id, repo_root):
    _log({"call": "current_sealed_key", "component_id": component_id})
    if MODE == "sealed":
        return SimpleNamespace(
            owners=["pipeline-team"],
            source_path="legacy/foo/",
            source_hash=_hash("0"),
            verifier_version="verifier-orchestrator@2.0.0",
        )
    return None


def current_provenance_key(component_id, repo_root):
    _log({"call": "current_provenance_key", "component_id": component_id})
    return SimpleNamespace(
        spec_bundle_hash=_hash("a"),
        spec_bundle_parts={"spec": _hash("b"), "dependency_code": _hash("c")},
        gate_versions={
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        },
        assets=[{"kind": "python", "path": ".", "definition_sha256": None,
                 "adapter_sha256": _hash("d"), "versions": {"python": "3.12.4"},
                 "lockfile_sha256": None}],
        drivers=[],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({"call": "check_provenance", "component_id": component_id})
    if MODE == "hit":
        return {"hit": True, "reason": None, "verification_report": _report(),
                "license_scan": _license(), "secret_scan": _secret(),
                "environment_changes": []}
    return {"hit": False, "reason": "no manifest", "verification_report": None,
            "license_scan": None, "secret_scan": None, "environment_changes": []}


def check_sealed_provenance(component_id, repo_root):
    _log({"call": "check_sealed_provenance", "component_id": component_id})
    return {"hit": False, "sealed": False, "reason": "not_sealed",
            "verification_report": None, "license_scan": None, "secret_scan": None,
            "owners": None, "source_hash": None, "written_at": None}
'''


SPEC_BUNDLE_ASSEMBLER = '''

class PreconditionFailure(Exception):
    pass


def assemble(component_id, repo_root, mode="cold"):
    _log({"call": "assemble", "component_id": component_id, "mode": mode})
    return {
        "component_id": component_id,
        "spec_bundle_hash": _hash("a"),
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": _hash("b"), "dependency_code": _hash("c")},
    }


def assemble_criterion(component_id, criterion_id, repo_root):
    _log({"call": "assemble_criterion", "component_id": component_id})
    return {"component_id": component_id, "criterion_id": criterion_id, "covers": "",
            "criterion_text": "", "requirement_text": "", "interface": "",
            "glossary": "", "dependency_interfaces": {}, "testing": ""}
'''


GENERATION_LOOP = '''

RETRIED_CATEGORIES = ("truncated_response", "missing_module", "empty_response",
                      "agent_budget_exhausted", "agent_unfinished", "undecodable_file",
                      "missing_asset", "malformed_layout")


def run_attempts(component_id, bundle, repo_root, model, *, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    base = Path(repo_root) / "verification" / "foo" / "generated-test"
    _log({"call": "run_attempts",
          "exists_001": (base / "test_ac_foo_001.py").exists(),
          "exists_002": (base / "test_ac_foo_002.py").exists(),
          "exists_003": (base / "test_ac_foo_003.py").exists(),
          "exists_helper": (base / "helper.py").exists()})
    generation_result = {
        "component_id": component_id,
        "spec_bundle_hash": _hash("a"),
        "model": model,
        "prompt_version": "v11",
        "cache_hit": False,
        "files": {"foo.py": "x = 1"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": retry_feedback,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                      "error_category": None, "surface_ok": True, "overall": "pass",
                      "failed_requirements": [], "transcript_sha256": None,
                      "reauthored_tests": []}],
        "generation_result": generation_result,
        "verification_report": _report(),
        "surface_report": {"ok": True, "findings": []},
    }


def make_closures(model, seed, repo_root, llm_backend=None):
    _log({"call": "make_closures"})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": None}

    return (test_author, judge)
'''


PROVENANCE_TRACKER = '''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    _log({"call": "write_attempt_record"})
    return {"attempt_id": "2026-01-01T00:00:00Z-aaaaaa", "component_id": component_id,
            "timestamp": "2026-01-01T00:00:00Z", "spec_bundle_hash": spec_bundle_hash,
            "generation": {}, "verification": None}
'''


VERIFIER_ORCHESTRATOR = '''

GATE_VERSION = "verifier-orchestrator@5.0.0"
DEFAULT_TEST_TIMEOUT = 300.0


def verify(component_id, repo_root, judge=None, test_author=None):
    _log({"call": "verify", "component_id": component_id})
    return _report()
'''


LICENSE_SCANNER = '''

def scan(component_id, repo_root):
    _log({"call": "license_scan", "component_id": component_id})
    return _license()


def gate_version(repo_root):
    return "license_scanner@4.0.0-no-reference-corpus"
'''


SECRET_SCANNER = '''

def scan(repo_root):
    _log({"call": "secret_scan"})
    return _secret()


def gate_version(repo_root):
    return "secret_scanner@4.0.0+detect-secrets.1.5.0"
'''


PROVENANCE_WRITER = '''

def write_provenance(component_id, inputs, repo_root):
    _log({"call": "write_provenance", "component_id": component_id})
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    _log({"call": "write_sealed_provenance", "component_id": component_id})
    return None
'''


SPEC_REVIEWER = '''

def open_contradictions(component_id, repo_root):
    _log({"call": "open_contradictions", "component_id": component_id})
    return []
'''


FAKES = {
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


def make_repo(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")

    write(
        repo_root / "specs/components/foo/component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\nFoo works.\n",
    )
    write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-003.md",
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n\nFoo works too.\n",
    )
    for name in TEST_NAMES:
        write(repo_root / (T + name), "x = 1")

    common = (
        "import json\n"
        "from pathlib import Path\n"
        "from types import SimpleNamespace\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "MODE = " + repr(mode) + "\n"
        + COMMON_BODY
    )
    for (slug, module), body in FAKES.items():
        write(repo_root / "gen" / slug / (module + ".py"), common + body)
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def exists(repo_root, name):
    return (repo_root / (T + name)).exists()


def test_miss_removes_unasked_tests_before_run_attempts(tmp_path):
    repo_root, log = make_repo(tmp_path, "miss")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == [
        T + "test_ac_foo_002.py",
        T + "test_ac_foo_003.py",
    ]
    runs = [e for e in read_log(log) if e["call"] == "run_attempts"]
    assert len(runs) == 1
    assert runs[0]["exists_002"] is False
    assert runs[0]["exists_003"] is False
    assert not exists(repo_root, "test_ac_foo_002.py")
    assert not exists(repo_root, "test_ac_foo_003.py")
    assert exists(repo_root, "test_ac_foo_001.py")
    assert exists(repo_root, "helper.py")


def test_short_circuiting_hit_removes_unasked_tests(tmp_path):
    repo_root, log = make_repo(tmp_path, "hit")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == [
        T + "test_ac_foo_002.py",
        T + "test_ac_foo_003.py",
    ]
    assert not exists(repo_root, "test_ac_foo_002.py")
    assert not exists(repo_root, "test_ac_foo_003.py")
    assert exists(repo_root, "test_ac_foo_001.py")
    assert exists(repo_root, "helper.py")


def test_sealed_component_removes_nothing(tmp_path):
    repo_root, log = make_repo(tmp_path, "sealed")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == []
    for name in TEST_NAMES:
        assert exists(repo_root, name), name


def test_cli_prints_removed_lines(tmp_path, capsys):
    repo_root, log = make_repo(tmp_path, "miss")
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    lines = [line.rstrip("\r") for line in out.splitlines()]

    assert rc == 0
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines