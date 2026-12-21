# hotdocs-criterion: sha256:e1603f1f57904a99d3ff065e23d9d6748cdc551ad82c84541cb352ffd3bdd766
import json
from pathlib import Path

import provenance_tracker


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(value):
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if hasattr(value, "keys"):
        return {k: value[k] for k in value.keys()}
    return dict(value)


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


def read_raw_log(path):
    path = Path(path)
    if not path.is_file():
        return []
    return [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


DEFAULT_GATES = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

DEFAULT_HASH = "sha256:" + "a" * 64


def verification_report(component_id, requirement_results):
    criteria = []
    i = 0
    for rid in sorted(requirement_results):
        i += 1
        res = requirement_results[rid]
        crit = {
            "id": "AC-FOO-00" + str(i),
            "covers": rid,
            "kind": "compiled",
            "result": res,
        }
        if res == "fail":
            crit["failure_detail"] = {"message": "check failed", "expected": 1, "actual": 2}
            crit["failure_origin"] = "implementation"
        criteria.append(crit)
    overall = "fail" if any(v == "fail" for v in requirement_results.values()) else "pass"
    return {
        "component_id": component_id,
        "criteria": criteria,
        "requirement_results": dict(requirement_results),
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [{
            "kind": "python", "path": ".", "definition_sha256": None,
            "adapter_sha256": "sha256:" + "b" * 64,
            "versions": {"python": "3.12.4"}, "lockfile_sha256": None,
        }],
        "drivers": [],
        "overall": overall,
    }


def license_scan(component_id, blocked):
    return {
        "component_id": component_id,
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.9 if blocked else 0.1,
        "block_threshold": 0.7,
        "blocked": blocked,
        "matches": ([{"reference_id": "ref-123", "license_family": "gpl-3.0",
                      "risk_tier": "medium", "score": 0.9}] if blocked else []),
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def stored_secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@0.0.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def hit_result(component_id, requirement_results=None, blocked=False):
    if requirement_results is None:
        requirement_results = {"R-FOO-001": "pass"}
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report(component_id, requirement_results),
        "license_scan": license_scan(component_id, blocked),
        "secret_scan": stored_secret_scan(),
        "environment_changes": [],
    }


def miss_result():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Fixture " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# Fixture " + slug + "\n"
        "\n"
        "A fixture component.\n"
    )
    write(Path(repo_root) / "specs" / "components" / slug / "component.md", text)


PROV_CHECKER_BODY = (
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "class ProvenanceKey:\n"
    "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
    "        self.spec_bundle_hash = spec_bundle_hash\n"
    "        self.spec_bundle_parts = spec_bundle_parts\n"
    "        self.gate_versions = gate_versions\n"
    "        self.assets = assets\n"
    "        self.drivers = drivers\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "    def to_dict(self):\n"
    "        return {'spec_bundle_hash': self.spec_bundle_hash,\n"
    "                'spec_bundle_parts': self.spec_bundle_parts,\n"
    "                'gate_versions': self.gate_versions,\n"
    "                'assets': self.assets, 'drivers': self.drivers}\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
    "    return ProvenanceKey(\n"
    "        KEY_HASH,\n"
    "        {'spec': KEY_HASH, 'dependency_code': 'sha256:' + '0' * 64},\n"
    "        dict(KEY_GATES),\n"
    "        [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "          'adapter_sha256': 'sha256:' + 'c' * 64,\n"
    "          'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
    "        [],\n"
    "    )\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'call': 'check_provenance', 'component_id': component_id,\n"
    "          'spec_bundle_hash': spec_bundle_hash,\n"
    "          'gate_versions': (dict(gate_versions) if gate_versions is not None else None)})\n"
    "    return copy.deepcopy(RESULTS.get(component_id, DEFAULT))\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)


IMPACT_BODY = (
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "@dataclass\n"
    "class ImpactedComponent:\n"
    "    component_id: str\n"
    "    reason: str\n"
    "    via: object = None\n"
    "    guarantee_ids: object = None\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "    def to_dict(self):\n"
    "        d = {'component_id': self.component_id, 'reason': self.reason, 'via': self.via}\n"
    "        if self.reason == 'transitive-guarantee':\n"
    "            d['guarantee_ids'] = self.guarantee_ids\n"
    "        return d\n"
    "\n"
    "@dataclass\n"
    "class BlastRadiusReport:\n"
    "    impacted: list\n"
    "    precondition_error: object = None\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "    def to_dict(self):\n"
    "        return {'impacted': [i.to_dict() for i in self.impacted],\n"
    "                'precondition_error': self.precondition_error}\n"
    "\n"
    "def compute_blast_radius(changed_ids, repo_root):\n"
    "    _log({'call': 'compute_blast_radius', 'changed_ids': list(changed_ids)})\n"
    "    return BlastRadiusReport(\n"
    "        impacted=[ImpactedComponent(c, r, v, None) for (c, r, v) in IMPACTED],\n"
    "        precondition_error=PRECONDITION_ERROR,\n"
    "    )\n"
)


GATE_RUNNER_BODY = (
    "\n"
    "def _log(name):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name}) + '\\n')\n"
    "\n"
    "def run_gates(*args, **kwargs):\n"
    "    _log('run_gates')\n"
    "    return {}\n"
    "\n"
    "def main(*args, **kwargs):\n"
    "    _log('main')\n"
    "    return 0\n"
    "\n"
    "def __getattr__(name):\n"
    "    if name.startswith('__'):\n"
    "        raise AttributeError(name)\n"
    "    def _called(*args, **kwargs):\n"
    "        _log(name)\n"
    "        return {}\n"
    "    return _called\n"
)


SECRET_BODY = (
    "\n"
    "def scan(repo_root):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(str(repo_root) + '\\n')\n"
    "    return {'flagged': False, 'matches': []}\n"
)


CAP_BODY = (
    "\n"
    "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
    "\n"
    "class UnknownCapabilityError(ValueError):\n"
    "    pass\n"
    "\n"
    "class ModelRequiredError(ValueError):\n"
    "    pass\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'run_capability_scenarios'})\n"
    "    return {}\n"
    "\n"
    "def check_capability_provenance(capability_id, repo_root):\n"
    "    _log({'call': 'check_capability_provenance', 'capability_id': capability_id})\n"
    "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
    "\n"
    "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
    "    _log({'call': 'run_capability_gates', 'capability_id': capability_id})\n"
    "    return {'hit': True, 'capability_scenario_report': {capability_id: {'overall': 'pass', 'scenarios': []}}}\n"
)


def build_repo(tmp_path, slugs, results=None, default=None,
               key_hash=DEFAULT_HASH, key_gates=None,
               impacted=None, precondition_error=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (repo_root / "specs" / "components").mkdir(parents=True, exist_ok=True)
    for slug in slugs:
        write_component(repo_root, slug)

    if results is None:
        results = {}
    if default is None:
        default = hit_result("comp-unknown")
    if key_gates is None:
        key_gates = dict(DEFAULT_GATES)
    if impacted is None:
        impacted = []

    paths = {
        "prov": str(logs / "provenance_checker.log"),
        "impact": str(logs / "impact_analyzer.log"),
        "gate": str(logs / "component_gate_runner.log"),
        "secret": str(logs / "secret_scanner.log"),
        "cap": str(logs / "capability_scenario_verifier.log"),
    }

    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "import copy\nimport json\n"
        + "LOG = " + repr(paths["prov"]) + "\n"
        + "RESULTS = " + repr(results) + "\n"
        + "DEFAULT = " + repr(default) + "\n"
        + "KEY_HASH = " + repr(key_hash) + "\n"
        + "KEY_GATES = " + repr(key_gates) + "\n"
        + PROV_CHECKER_BODY,
    )
    write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        "import json\nfrom dataclasses import dataclass\n"
        + "LOG = " + repr(paths["impact"]) + "\n"
        + "IMPACTED = " + repr([tuple(x) for x in impacted]) + "\n"
        + "PRECONDITION_ERROR = " + repr(precondition_error) + "\n"
        + IMPACT_BODY,
    )
    write(
        repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py",
        "import json\n" + "LOG = " + repr(paths["gate"]) + "\n" + GATE_RUNNER_BODY,
    )
    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "LOG = " + repr(paths["secret"]) + "\n" + SECRET_BODY,
    )
    write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        "import json\n" + "LOG = " + repr(paths["cap"]) + "\n" + CAP_BODY,
    )
    return repo_root, paths


def calls(log_path, name):
    return [e for e in read_log(log_path) if e.get("call") == name]


# ---------------------------------------------------------------------------
# scenarios
# ---------------------------------------------------------------------------

def test_blast_radius_hit_and_miss_without_gate_runner(tmp_path):
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha", "beta", "gamma"],
        results={
            "comp-alpha": hit_result("comp-alpha"),
            "comp-beta": miss_result(),
            "comp-gamma": hit_result("comp-gamma"),
        },
        impacted=[
            ("comp-alpha", "direct", None),
            ("comp-beta", "transitive-interface", "comp-alpha"),
        ],
    )

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    components = as_mapping(field(report, "components"))
    assert set(components.keys()) == {"comp-alpha", "comp-beta"}
    reasons = list(field(report, "not_ready_reasons"))
    assert any("comp-beta" in r for r in reasons), reasons
    assert field(report, "ready") is False
    assert read_raw_log(paths["gate"]) == []


def test_precondition_error_makes_scope_unknown(tmp_path):
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha", "beta"],
        impacted=[],
        precondition_error=err,
    )

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert as_mapping(field(report, "components")) == {}
    assert calls(paths["prov"], "check_provenance") == []
    assert read_raw_log(paths["gate"]) == []


def test_no_changed_ids_checks_whole_corpus(tmp_path):
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha", "beta"],
        results={
            "comp-alpha": hit_result("comp-alpha"),
            "comp-beta": hit_result("comp-beta"),
        },
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    checked = {e["component_id"] for e in calls(paths["prov"], "check_provenance")}
    assert checked == {"comp-alpha", "comp-beta"}
    components = as_mapping(field(report, "components"))
    assert set(components.keys()) == {"comp-alpha", "comp-beta"}
    assert read_raw_log(paths["gate"]) == []


def test_empty_corpus_without_gen_uses_tool_checker_and_is_ready(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert as_mapping(field(report, "components")) == {}


def test_failing_verification_report_names_failing_rids_only(tmp_path):
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha"],
        results={
            "comp-alpha": hit_result(
                "comp-alpha", {"R-FOO-001": "pass", "R-FOO-002": "fail"}
            ),
        },
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    matching = [
        r for r in reasons
        if "comp-alpha" in r and "verification" in r and "R-FOO-002" in r
    ]
    assert matching, reasons
    assert all("R-FOO-001" not in r for r in matching), matching
    assert read_raw_log(paths["gate"]) == []


def test_blocked_license_scan_is_named(tmp_path):
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha"],
        results={
            "comp-alpha": hit_result("comp-alpha", {"R-FOO-001": "pass"}, blocked=True),
        },
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    assert any("comp-alpha" in r and "license_scan" in r for r in reasons), reasons
    assert read_raw_log(paths["gate"]) == []


def test_provenance_key_passed_unchanged_to_check_provenance(tmp_path):
    repo_root, paths = build_repo(
        tmp_path,
        ["alpha", "beta"],
        results={
            "comp-alpha": hit_result("comp-alpha"),
            "comp-beta": hit_result("comp-beta"),
        },
        key_hash="sha256:k1",
        key_gates={"verifier": "v@1"},
    )

    provenance_tracker.check_readiness(repo_root)

    checks = calls(paths["prov"], "check_provenance")
    assert {e["component_id"] for e in checks} == {"comp-alpha", "comp-beta"}
    for e in checks:
        assert e["spec_bundle_hash"] == "sha256:k1"
        assert e["gate_versions"] == {"verifier": "v@1"}