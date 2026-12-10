# hotdocs-criterion: sha256:3ff551b65bca255c47c2e7040f7d2c773eff216095032753d8cb8b8e3edd5452
import copy
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_log(path):
    path = Path(path)
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def make_component(repo_root, slug):
    cid = "comp-" + slug
    text = (
        "---\n"
        "id: " + cid + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + cid + "\n"
        "\n"
        "A fixture component.\n"
    )
    write(Path(repo_root) / "specs" / "components" / slug / "component.md", text)
    return cid


PYTHON_ASSET = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:" + "0" * 64,
    "versions": {"python": "3.12.4"},
    "lockfile_sha256": None,
}


def passing_report(cid):
    return {
        "component_id": cid,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [dict(PYTHON_ASSET)],
        "drivers": [],
        "overall": "pass",
    }


def failing_report(cid):
    return {
        "component_id": cid,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "compiled",
                "result": "fail",
                "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
                "failure_origin": "implementation",
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [dict(PYTHON_ASSET)],
        "drivers": [],
        "overall": "fail",
    }


def license_scan(cid, blocked=False):
    return {
        "component_id": cid,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.85 if blocked else 0.1,
        "block_threshold": 0.70,
        "blocked": blocked,
        "matches": (
            [{"reference_id": "ref-1", "license_family": "gpl-3.0", "risk_tier": "high", "score": 0.85}]
            if blocked
            else []
        ),
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def stored_secret_scan():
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


def hit(cid, report=None, blocked=False):
    return {
        "hit": True,
        "reason": None,
        "verification_report": report if report is not None else passing_report(cid),
        "license_scan": license_scan(cid, blocked=blocked),
        "secret_scan": stored_secret_scan(),
        "environment_changes": [],
    }


def miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


DEFAULT_GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


PC_BODY = '''
import copy
import json


class ProvenanceKey:
    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):
        self.spec_bundle_hash = spec_bundle_hash
        self.spec_bundle_parts = spec_bundle_parts
        self.gate_versions = gate_versions
        self.assets = assets
        self.drivers = drivers


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\\n")


def current_sealed_key(component_id, repo_root):
    _log({"call": "current_sealed_key", "component_id": component_id})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"call": "current_provenance_key", "component_id": component_id})
    return ProvenanceKey(
        KEY_HASH,
        {"spec": KEY_HASH, "dependency_code": "sha256:" + "0" * 64},
        dict(KEY_GV),
        [copy.deepcopy(ASSET)],
        [],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({
        "call": "check_provenance",
        "component_id": component_id,
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": gate_versions,
    })
    if component_id in RESULTS:
        return copy.deepcopy(RESULTS[component_id])
    return copy.deepcopy(DEFAULT_RESULT)


def check_sealed_provenance(component_id, repo_root):
    _log({"call": "check_sealed_provenance", "component_id": component_id})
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


def write_provenance_checker(repo_root, log, results, default_result,
                             key_hash="sha256:" + "a" * 64, key_gv=None):
    if key_gv is None:
        key_gv = dict(DEFAULT_GATE_VERSIONS)
    src = (
        "LOG = " + repr(str(log)) + "\n"
        + "RESULTS = " + repr(results) + "\n"
        + "DEFAULT_RESULT = " + repr(default_result) + "\n"
        + "KEY_HASH = " + repr(key_hash) + "\n"
        + "KEY_GV = " + repr(key_gv) + "\n"
        + "ASSET = " + repr(PYTHON_ASSET) + "\n"
        + PC_BODY
    )
    write(Path(repo_root) / "gen" / "provenance-checker" / "provenance_checker.py", src)


IA_BODY = '''
import json


class ImpactedComponent:
    def __init__(self, component_id, reason, via, guarantee_ids=None):
        self.component_id = component_id
        self.reason = reason
        self.via = via
        self.guarantee_ids = guarantee_ids

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def to_dict(self):
        d = {"component_id": self.component_id, "reason": self.reason, "via": self.via}
        if self.reason == "transitive-guarantee":
            d["guarantee_ids"] = list(self.guarantee_ids or [])
        return d


class BlastRadiusReport:
    def __init__(self, impacted, precondition_error):
        self.impacted = impacted
        self.precondition_error = precondition_error

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def to_dict(self):
        return {
            "impacted": [i.to_dict() for i in self.impacted],
            "precondition_error": self.precondition_error,
        }


def compute_blast_radius(changed_ids, repo_root):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": "compute_blast_radius", "changed_ids": list(changed_ids)}) + "\\n")
    return BlastRadiusReport(
        [ImpactedComponent(c, r, v) for (c, r, v) in IMPACTED],
        PRECONDITION,
    )
'''


def write_impact_analyzer(repo_root, log, impacted, precondition):
    src = (
        "LOG = " + repr(str(log)) + "\n"
        + "IMPACTED = " + repr(impacted) + "\n"
        + "PRECONDITION = " + repr(precondition) + "\n"
        + IA_BODY
    )
    write(Path(repo_root) / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


SS_BODY = '''
def scan(repo_root):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(str(repo_root) + "\\n")
    return {"flagged": False, "matches": []}


def gate_version(repo_root):
    return "secret_scanner@0.0.0"
'''


def write_secret_scanner(repo_root, log):
    src = "LOG = " + repr(str(log)) + "\n" + SS_BODY
    write(Path(repo_root) / "gen" / "secret-scanner" / "secret_scanner.py", src)


GR_BODY = '''
import json

with open(LOG, "a", encoding="utf-8") as _fh:
    _fh.write(json.dumps({"call": "import"}) + "\\n")


def _make(name):
    def _f(*args, **kwargs):
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"call": name}) + "\\n")
        return {"ok": False}
    return _f


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _make(name)
'''


def write_gate_runner(repo_root, log):
    src = "LOG = " + repr(str(log)) + "\n" + GR_BODY
    write(Path(repo_root) / "gen" / "component-gate-runner" / "component_gate_runner.py", src)


CSV_BODY = '''
import json

GATE_VERSION = "capability_scenario_verifier@4.0.0"


class UnknownCapabilityError(ValueError):
    pass


class ModelRequiredError(ValueError):
    pass


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\\n")


def _hit(capability_id):
    return {
        "hit": True,
        "capability_scenario_report": {capability_id: {"overall": "pass", "scenarios": []}},
    }


def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):
    _log({"call": "run_capability_scenarios"})
    return {}


def check_capability_provenance(capability_id, repo_root):
    _log({"call": "check_capability_provenance", "capability_id": capability_id})
    return _hit(capability_id)


def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):
    _log({"call": "run_capability_gates", "capability_id": capability_id})
    return _hit(capability_id)
'''


def write_capability_verifier(repo_root, log):
    src = "LOG = " + repr(str(log)) + "\n" + CSV_BODY
    write(Path(repo_root) / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py", src)


def setup_repo(tmp_path, slugs, results, default_result, impacted=None, precondition=None,
               key_hash="sha256:" + "a" * 64, key_gv=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (repo_root / "specs" / "components").mkdir(parents=True, exist_ok=True)
    for slug in slugs:
        make_component(repo_root, slug)
    paths = {
        "pc": logs / "provenance_checker.log",
        "ia": logs / "impact_analyzer.log",
        "ss": logs / "secret_scanner.log",
        "gr": logs / "gate_runner.log",
        "csv": logs / "capability.log",
    }
    write_provenance_checker(repo_root, paths["pc"], results, default_result, key_hash, key_gv)
    write_impact_analyzer(repo_root, paths["ia"], impacted or [], precondition)
    write_secret_scanner(repo_root, paths["ss"])
    write_gate_runner(repo_root, paths["gr"])
    write_capability_verifier(repo_root, paths["csv"])
    return repo_root, paths


def check_calls(paths):
    return [e for e in read_log(paths["pc"]) if e.get("call") == "check_provenance"]


def reasons_for(report, cid):
    return [r for r in field(report, "not_ready_reasons") if cid in r]


def test_blast_radius_hit_and_miss_never_calls_gate_runner(tmp_path):
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha", "beta"],
        {"comp-alpha": hit("comp-alpha"), "comp-beta": miss()},
        hit("comp-unknown"),
        impacted=[
            ("comp-alpha", "direct", None),
            ("comp-beta", "transitive-interface", "comp-alpha"),
        ],
    )
    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components.keys()) == {"comp-alpha", "comp-beta"}
    assert len(components) == 2
    assert field(report, "ready") is False
    assert reasons_for(report, "comp-beta"), field(report, "not_ready_reasons")
    assert read_log(paths["gr"]) == []
    assert not paths["gr"].exists()


def test_precondition_error_reports_blast_radius_unavailable(tmp_path):
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha", "beta"],
        {},
        hit("comp-unknown"),
        impacted=[],
        precondition=err,
    )
    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert len(field(report, "components")) == 0
    assert check_calls(paths) == []
    assert not paths["gr"].exists()


def test_no_changed_ids_checks_every_component_whole_corpus(tmp_path):
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha", "beta", "gamma"],
        {},
        hit("comp-any"),
    )
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    checked = {e["component_id"] for e in check_calls(paths)}
    assert checked == {"comp-alpha", "comp-beta", "comp-gamma"}
    assert set(field(report, "components").keys()) == {"comp-alpha", "comp-beta", "comp-gamma"}
    assert not paths["gr"].exists()


def test_empty_corpus_without_gen_uses_tool_checker_and_is_ready(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    assert len(field(report, "components")) == 0
    assert field(report, "ready") is True


def test_failing_verification_report_names_failed_requirement_only(tmp_path):
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha"],
        {"comp-alpha": hit("comp-alpha", report=failing_report("comp-alpha"))},
        hit("comp-any"),
    )
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    entries = reasons_for(report, "comp-alpha")
    assert entries, field(report, "not_ready_reasons")
    matching = [e for e in entries if "verification" in e and "R-FOO-002" in e]
    assert matching, entries
    for e in matching:
        assert "R-FOO-001" not in e
    assert not paths["gr"].exists()


def test_blocked_license_scan_is_named(tmp_path):
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha"],
        {"comp-alpha": hit("comp-alpha", blocked=True)},
        hit("comp-any"),
    )
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    entries = reasons_for(report, "comp-alpha")
    assert any("license_scan" in e for e in entries), field(report, "not_ready_reasons")
    assert not paths["gr"].exists()


def test_check_provenance_receives_key_values_unchanged(tmp_path):
    repo_root, paths = setup_repo(
        tmp_path,
        ["alpha", "beta"],
        {},
        hit("comp-any"),
        key_hash="sha256:k1",
        key_gv={"verifier": "v@1"},
    )
    provenance_tracker.check_readiness(repo_root)

    calls = check_calls(paths)
    assert {c["component_id"] for c in calls} == {"comp-alpha", "comp-beta"}
    for c in calls:
        assert c["spec_bundle_hash"] == "sha256:k1"
        assert c["gate_versions"] == {"verifier": "v@1"}