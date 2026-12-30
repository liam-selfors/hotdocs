# hotdocs-criterion: sha256:e66065c589f6b2aa6411e46e67b1770252e028f984b175f417271c1e34b248fc
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DEFAULT_KEY = {
    "spec_bundle_hash": "sha256:h",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "gate_versions": {"verifier": "v@1"},
    "testing_hash": "sha256:e",
}


PROVENANCE_CHECKER_BODY = r'''
import json
from types import SimpleNamespace


def _log(entry):
    with open(CONFIG["log"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=repr) + "\n")


def _v(component_id):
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
        "overall": "pass",
    }


def _l(component_id):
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


def _s():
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


def current_sealed_key(component_id, repo_root):
    _log({"fn": "current_sealed_key", "component_id": component_id})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"fn": "current_provenance_key", "component_id": component_id})
    k = CONFIG["key"]
    return SimpleNamespace(
        spec_bundle_hash=k["spec_bundle_hash"],
        spec_bundle_parts=dict(k["spec_bundle_parts"]),
        gate_versions=dict(k["gate_versions"]),
        assets=[],
        drivers=[],
        indirect_code={},
        testing_hash=k["testing_hash"],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({
        "fn": "check_provenance",
        "component_id": component_id,
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": dict(gate_versions) if gate_versions is not None else None,
    })
    spec = CONFIG["results"].get(component_id, {"kind": "hit"})
    if spec["kind"] == "miss":
        return {
            "hit": False,
            "reason": spec.get("reason", "no manifest"),
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "environment_changes": [],
            "environment_error": None,
            "code_changes": [],
            "notes": [],
        }
    v = _v(component_id)
    v.update(spec.get("verification_report", {}))
    l = _l(component_id)
    l.update(spec.get("license_scan", {}))
    return {
        "hit": True,
        "reason": None,
        "verification_report": v,
        "license_scan": l,
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log({"fn": "check_sealed_provenance", "component_id": component_id})
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": "pass"},
        "license_scan": None,
        "secret_scan": None,
        "owners": ["pipeline-team"],
        "source_hash": "sha256:k",
        "written_at": "2026-11-02T00:00:00Z",
    }
'''


IMPACT_ANALYZER_BODY = r'''
import json


def compute_blast_radius(changed_ids, repo_root):
    with open(CONFIG["log"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"changed_ids": list(changed_ids)}) + "\n")
    return {
        "impacted": [dict(e) for e in CONFIG["impacted"]],
        "precondition_error": CONFIG["precondition_error"],
    }
'''


SECRET_SCANNER_BODY = r'''
def scan(repo_root):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(str(repo_root) + "\n")
    return {"flagged": False, "matches": []}


def gate_version(repo_root):
    return "ss@1"
'''


GATE_RUNNER_BODY = r'''
with open(LOG, "a", encoding="utf-8") as _fh:
    _fh.write("loaded\n")
'''


def write_component(repo_root, slug):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = (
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
    )
    (d / "component.md").write_text(text, encoding="utf-8")


def write_module(repo_root, slug, module_name, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def plant_provenance_checker(repo_root, log_path, results=None, key=None):
    config = {
        "log": str(log_path),
        "key": key if key is not None else DEFAULT_KEY,
        "results": results or {},
    }
    source = "CONFIG = " + repr(config) + "\n" + PROVENANCE_CHECKER_BODY
    write_module(repo_root, "provenance-checker", "provenance_checker", source)


def plant_impact_analyzer(repo_root, log_path, impacted, precondition_error=None):
    config = {
        "log": str(log_path),
        "impacted": impacted,
        "precondition_error": precondition_error,
    }
    source = "CONFIG = " + repr(config) + "\n" + IMPACT_ANALYZER_BODY
    write_module(repo_root, "impact-analyzer", "impact_analyzer", source)


def plant_secret_scanner(repo_root, log_path):
    source = "LOG = " + repr(str(log_path)) + "\n" + SECRET_SCANNER_BODY
    write_module(repo_root, "secret-scanner", "secret_scanner", source)


def plant_gate_runner(repo_root, log_path):
    source = "LOG = " + repr(str(log_path)) + "\n" + GATE_RUNNER_BODY
    write_module(repo_root, "component-gate-runner", "component_gate_runner", source)


def read_log(path):
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def check_calls(path):
    return [e for e in read_log(path) if e.get("fn") == "check_provenance"]


def setup(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo_root.mkdir()
    logs.mkdir()
    return repo_root, logs


def test_blast_radius_hit_and_miss_never_calls_gate_runner(tmp_path):
    repo_root, logs = setup(tmp_path)
    write_component(repo_root, "alpha")
    write_component(repo_root, "beta")
    plant_provenance_checker(
        repo_root,
        logs / "pc.log",
        results={"comp-alpha": {"kind": "hit"}, "comp-beta": {"kind": "miss", "reason": "no manifest"}},
    )
    plant_impact_analyzer(
        repo_root,
        logs / "ia.log",
        impacted=[
            {"component_id": "comp-alpha", "reason": "direct", "via": None},
            {"component_id": "comp-beta", "reason": "transitive-interface", "via": "comp-alpha"},
        ],
    )
    plant_secret_scanner(repo_root, logs / "ss.log")
    gate_log = logs / "gate.log"
    plant_gate_runner(repo_root, gate_log)

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components.keys()) == {"comp-alpha", "comp-beta"}
    assert len(components) == 2
    reasons = field(report, "not_ready_reasons")
    assert any("comp-beta" in r for r in reasons), reasons
    assert field(report, "ready") is False
    assert not gate_log.exists()


def test_precondition_error_checks_nothing(tmp_path):
    repo_root, logs = setup(tmp_path)
    write_component(repo_root, "alpha")
    pc_log = logs / "pc.log"
    plant_provenance_checker(repo_root, pc_log)
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    plant_impact_analyzer(repo_root, logs / "ia.log", impacted=[], precondition_error=err)
    plant_secret_scanner(repo_root, logs / "ss.log")

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert len(field(report, "components")) == 0
    assert check_calls(pc_log) == []


def test_no_changed_ids_checks_whole_corpus(tmp_path):
    repo_root, logs = setup(tmp_path)
    for slug in ("alpha", "beta", "gamma"):
        write_component(repo_root, slug)
    pc_log = logs / "pc.log"
    plant_provenance_checker(repo_root, pc_log)
    plant_secret_scanner(repo_root, logs / "ss.log")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    checked = {e["component_id"] for e in check_calls(pc_log)}
    assert checked == {"comp-alpha", "comp-beta", "comp-gamma"}


def test_empty_corpus_without_gen_is_ready(tmp_path):
    repo_root, _logs = setup(tmp_path)
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert len(field(report, "components")) == 0


def test_failing_verification_report_names_failing_rids(tmp_path):
    repo_root, logs = setup(tmp_path)
    write_component(repo_root, "alpha")
    plant_provenance_checker(
        repo_root,
        logs / "pc.log",
        results={
            "comp-alpha": {
                "kind": "hit",
                "verification_report": {
                    "overall": "fail",
                    "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
                },
            }
        },
    )
    plant_secret_scanner(repo_root, logs / "ss.log")
    gate_log = logs / "gate.log"
    plant_gate_runner(repo_root, gate_log)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    entries = [r for r in reasons if "comp-alpha" in r and "verification" in r]
    assert entries, reasons
    for entry in entries:
        assert "R-FOO-002" in entry
        assert "R-FOO-001" not in entry
    for r in reasons:
        if "comp-alpha" in r:
            assert "R-FOO-001" not in r
    assert not gate_log.exists()


def test_blocked_license_scan_is_named(tmp_path):
    repo_root, logs = setup(tmp_path)
    write_component(repo_root, "alpha")
    plant_provenance_checker(
        repo_root,
        logs / "pc.log",
        results={"comp-alpha": {"kind": "hit", "license_scan": {"blocked": True}}},
    )
    plant_secret_scanner(repo_root, logs / "ss.log")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    entries = [r for r in reasons if "comp-alpha" in r]
    assert any("license_scan" in r for r in entries), reasons


def test_key_values_passed_unchanged_to_check_provenance(tmp_path):
    repo_root, logs = setup(tmp_path)
    write_component(repo_root, "alpha")
    write_component(repo_root, "beta")
    pc_log = logs / "pc.log"
    key = {
        "spec_bundle_hash": "sha256:k1",
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "gate_versions": {"verifier": "v@1"},
        "testing_hash": "sha256:e",
    }
    plant_provenance_checker(repo_root, pc_log, key=key)
    plant_secret_scanner(repo_root, logs / "ss.log")

    provenance_tracker.check_readiness(repo_root)

    calls = check_calls(pc_log)
    assert {c["component_id"] for c in calls} == {"comp-alpha", "comp-beta"}
    for c in calls:
        assert c["spec_bundle_hash"] == "sha256:k1"
        assert c["gate_versions"] == {"verifier": "v@1"}