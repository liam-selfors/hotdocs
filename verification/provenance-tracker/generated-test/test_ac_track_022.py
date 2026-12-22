# hotdocs-criterion: sha256:ac55e26018b58f6b999baef6efad67f221842bbeee5f26a5da65da630f8cdb73
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_TEMPLATE_HEAD = "---\n"


def write_component(repo_root, slug, title, capability_id):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "realizes: [" + capability_id + "]\n"
        + "---\n\n"
        + "# " + title + "\n\n"
        + "A fixture component.\n"
    )
    (d / "component.md").write_text(text)


PROVENANCE_CHECKER_BODY = '''
import json


class _Key:
    def __init__(self):
        self.spec_bundle_hash = "sha256:" + "0" * 64
        self.spec_bundle_parts = {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}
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
    return None


def current_provenance_key(component_id, repo_root):
    return _Key()


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    return {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "requirement_results": {}},
        "license_scan": {"blocked": False},
        "secret_scan": None,
        "environment_changes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    return {
        "hit": False,
        "sealed": False,
        "reason": "not_sealed",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }
'''


CAPABILITY_VERIFIER_BODY = '''
import json

GATE_VERSION = "capability_scenario_verifier@5.0.0"


class UnknownCapabilityError(ValueError):
    pass


class ModelRequiredError(ValueError):
    pass


def _log(entry):
    with open(LOG, "a") as f:
        f.write(json.dumps(entry) + "\\n")


def _report(capability_id, result):
    return {capability_id: {"overall": result, "scenarios": [
        {"id": "CS-1", "kind": "compiled", "result": result}]}}


def check_capability_provenance(capability_id, repo_root):
    _log({"fn": "check", "capability_id": capability_id, "repo_root": str(repo_root)})
    return {
        "hit": True,
        "reason": None,
        "capability_scenario_report": _report(capability_id, "pass"),
        "environment_changes": [],
    }


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):
    _log({
        "fn": "gates",
        "capability_id": capability_id,
        "repo_root": str(repo_root),
        "model": model,
        "seed": seed,
        "llm_backend": None if llm_backend is None else repr(llm_backend),
        "rerun": rerun,
    })
    return {
        "hit": False,
        "reason": None,
        "capability_scenario_report": _report(capability_id, GATES_RESULT),
        "environment_changes": [],
    }


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    _log({"fn": "run_scenarios", "blast_radius": list(blast_radius)})
    report = {}
    return report


def rerun_capability_scenarios(capability_id, repo_root):
    _log({"fn": "rerun_scenarios", "capability_id": capability_id})
    return _report(capability_id, "pass")
'''


SECRET_SCANNER_BODY = '''
def scan(repo_root):
    with open(LOG, "a") as f:
        f.write(str(repo_root) + "\\n")
    return {"flagged": False, "matches": []}


def scan_files(paths, repo_root=None):
    return {"flagged": False, "matches": []}


def gate_version(repo_root):
    return "secret_scanner@0.0.0"


def propose(repo_root):
    return {"allowlist": {"version": 1, "entries": []}, "ineligible": []}
'''


IMPACT_ANALYZER_BODY = '''
def compute_blast_radius(changed_ids, repo_root):
    with open(LOG, "a") as f:
        f.write(",".join(changed_ids) + "\\n")
    return {
        "impacted": [{"component_id": "comp-foo", "reason": "direct", "via": None}],
        "precondition_error": None,
    }
'''


def write_module(repo_root, slug, header, body):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(header + body)


def build_repo(base, gates_result="pass", with_impact=False):
    base.mkdir(parents=True, exist_ok=True)
    base = base.resolve()
    repo_root = base / "repo"
    repo_root.mkdir()
    logs = base / "logs"
    logs.mkdir()
    cap_log = logs / "capability.log"
    secret_log = logs / "secret.log"
    impact_log = logs / "impact.log"

    write_component(repo_root, "foo", "Foo", "P-FOO")
    write_component(repo_root, "bar", "Bar", "P-BAR")

    write_module(repo_root, "provenance-checker", "", PROVENANCE_CHECKER_BODY)
    write_module(
        repo_root,
        "capability-scenario-verifier",
        "LOG = " + repr(str(cap_log)) + "\n" + "GATES_RESULT = " + repr(gates_result) + "\n",
        CAPABILITY_VERIFIER_BODY,
    )
    write_module(repo_root, "secret-scanner", "LOG = " + repr(str(secret_log)) + "\n", SECRET_SCANNER_BODY)
    if with_impact:
        write_module(repo_root, "impact-analyzer", "LOG = " + repr(str(impact_log)) + "\n", IMPACT_ANALYZER_BODY)
    return repo_root, cap_log


def read_calls(cap_log):
    if not cap_log.exists():
        return []
    return [json.loads(line) for line in cap_log.read_text().splitlines() if line.strip()]


def test_rerun_runs_gates_with_rerun_and_checks_others(tmp_path):
    repo_root, cap_log = build_repo(tmp_path / "s1")
    report = provenance_tracker.check_readiness(repo_root, model="m", seed=3, rerun=["P-FOO"])
    assert field(report, "ready") is True
    calls = read_calls(cap_log)
    gates = [c for c in calls if c["fn"] == "gates"]
    checks = [c for c in calls if c["fn"] == "check"]
    assert len(gates) == 1
    g = gates[0]
    assert g["capability_id"] == "P-FOO"
    assert str(Path(g["repo_root"])) == str(repo_root)
    assert g["model"] == "m"
    assert g["seed"] == 3
    assert g["llm_backend"] is None
    assert g["rerun"] is True
    assert [c["capability_id"] for c in checks] == ["P-BAR"]


def test_rerun_outside_scope_is_still_checked(tmp_path):
    repo_root, cap_log = build_repo(tmp_path / "s2", with_impact=True)
    provenance_tracker.check_readiness(repo_root, ["comp-foo"], model="m", rerun=["P-BAR"])
    calls = read_calls(cap_log)
    gates = [c for c in calls if c["fn"] == "gates"]
    checks = [c for c in calls if c["fn"] == "check"]
    assert [c["capability_id"] for c in gates] == ["P-BAR"]
    assert gates[0]["rerun"] is True
    assert [c["capability_id"] for c in checks] == ["P-FOO"]


def test_rerun_failure_is_reported(tmp_path):
    repo_root, cap_log = build_repo(tmp_path / "s3", gates_result="fail")
    report = provenance_tracker.check_readiness(repo_root, model="m", rerun=["P-FOO"])
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: capability scenarios failed: CS-1"]


def _recording_fake(received):
    def fake_check_readiness(
        repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
        *, rerun_on_env_drift=False, rerun=None,
    ):
        received.append({"repo_root": repo_root, "changed_ids": changed_ids, "model": model,
                         "seed": seed, "rerun": rerun})
        return {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
        }
    return fake_check_readiness


def test_main_passes_repeated_rerun_values(tmp_path, monkeypatch, capsys):
    repo_root, _ = build_repo(tmp_path / "s4")
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_fake(received))
    code = provenance_tracker.main([
        "verify", "--rerun=P-FOO", "--rerun", "P-BAR", "--model=m",
        "--repo-root=" + str(repo_root),
    ])
    assert code == 0
    assert len(received) == 1
    assert list(received[0]["rerun"]) == ["P-FOO", "P-BAR"]


def test_main_rerun_usage_errors(tmp_path, monkeypatch, capsys):
    repo_root, _ = build_repo(tmp_path / "s5")
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_fake(received))

    capsys.readouterr()
    code1 = provenance_tracker.main(["verify", "--rerun=P-FOO", "--repo-root=" + str(repo_root)])
    err1 = capsys.readouterr().err
    assert code1 == 2
    assert err1.splitlines()[0] == "usage error: --rerun needs --model"

    code2 = provenance_tracker.main([
        "verify", "--rerun=P-NOPE", "--model=m", "--repo-root=" + str(repo_root),
    ])
    err2 = capsys.readouterr().err
    assert code2 == 2
    assert err2.splitlines()[0] == "usage error: no component realizes P-NOPE"

    assert received == []