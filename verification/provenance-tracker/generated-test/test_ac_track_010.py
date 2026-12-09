# hotdocs-criterion: sha256:82282f33f8d88fd9df103628240e4add72ae300999b90538ca8214606b13e4e2
"""AC-TRACK-010: check_readiness checks intersecting capabilities through
capability-scenario-verifier (check, then run gates only on a miss with a model)."""

from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PASS_VERIFICATION = {
    "component_id": "comp-x",
    "criteria": [
        {"id": "AC-X-001", "covers": "R-X-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-X-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.9,
    "mutation_error": None,
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "component_id": "comp-x",
    "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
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

SECRET_SCAN = {
    "scope": "full",
    "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

PASSING_REPORT = {"P-FOO": {"overall": "pass", "scenarios": [
    {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"}]}}

FAILING_REPORT = {"P-FOO": {"overall": "fail", "scenarios": [
    {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"},
    {"id": "CS-FOO-002", "kind": "llm-judge", "result": "fail"},
    {"id": "CS-FOO-003", "kind": "llm-judge", "result": "skipped"},
    {"id": "CS-FOO-004", "kind": "generated-test", "result": "fail"}]}}

EMPTY_REPORT = {"P-FOO": {"overall": "fail", "scenarios": []}}

MISS = {"hit": False, "capability_scenario_report": None}

NO_SCENARIOS_REASON = (
    "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug, realizes):
    upper = slug.upper()
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Component " + slug,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
    ]
    if realizes:
        lines.append("realizes: [" + ", ".join(realizes) + "]")
    lines += ["---", "", "# Component " + slug, "", "A fixture component.", ""]
    base = repo_root / "specs" / "components" / slug
    write(base / "component.md", "\n".join(lines))
    write(base / "requirements" / ("R-" + upper + "-001.md"),
          "# R-" + upper + "-001\n\nThe component MUST do its thing.\n")
    write(base / "acceptance" / ("AC-" + upper + "-001.md"),
          "# AC-" + upper + "-001\n\nCovers: R-" + upper + "-001\nKind: llm-judge\n\n"
          "It does its thing.\n")
    write(base / "constraints.md", "# Constraints\n\nNone.\n")


def build_repo(tmp_path, check_result, gates_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")

    write_component(repo_root, "foo", ["P-FOO"])
    write_component(repo_root, "bar", [])
    write(repo_root / "specs" / "product" / "foo.md",
          "---\nid: P-FOO\ntitle: Foo capability\nstatus: draft\nowners: [pipeline-team]\n---\n\n"
          "# P-FOO\n\nThe product can foo.\n\n## CS-FOO-001\n\nKind: compiled\n")

    # provenance-checker stand-in
    pc = (
        "LOG = " + repr(str(log)) + "\n"
        "VERIFICATION = " + repr(PASS_VERIFICATION) + "\n"
        "LICENSE = " + repr(LICENSE_SCAN) + "\n"
        "SECRET = " + repr(SECRET_SCAN) + "\n"
        "import copy\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    report = copy.deepcopy(VERIFICATION)\n"
        "    report['component_id'] = component_id\n"
        "    lic = copy.deepcopy(LICENSE)\n"
        "    lic['component_id'] = component_id\n"
        "    return {'hit': True, 'reason': None, 'verification_report': report,\n"
        "            'license_scan': lic, 'secret_scan': copy.deepcopy(SECRET),\n"
        "            'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", pc)

    # capability-scenario-verifier stand-in
    csv = (
        "LOG = " + repr(str(log)) + "\n"
        "CHECK_RESULT = " + repr(check_result) + "\n"
        "GATES_RESULT = " + repr(gates_result) + "\n"
        "import copy\n"
        "GATE_VERSION = 'capability_scenario_verifier@4.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios')\n"
        "    raise AssertionError('run_capability_scenarios must never be called')\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance ' + str(capability_id))\n"
        "    return copy.deepcopy(CHECK_RESULT)\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None):\n"
        "    _log('run_capability_gates ' + str(capability_id) + ' ' + repr(model) + ' ' + repr(seed))\n"
        "    return copy.deepcopy(GATES_RESULT)\n"
    )
    write(repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py", csv)

    # secret-scanner stand-in
    ss = (
        "LOG = " + repr(str(log)) + "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('scan ' + str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", ss)

    # impact-analyzer stand-in (harmless if unused in whole-corpus mode)
    ia = (
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {'impacted': [\n"
        "        {'component_id': 'comp-bar', 'reason': 'direct', 'via': None, 'guarantee_ids': None},\n"
        "        {'component_id': 'comp-foo', 'reason': 'direct', 'via': None, 'guarantee_ids': None},\n"
        "    ], 'precondition_error': None}\n"
    )
    write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", ia)

    return repo_root, log


def calls(log):
    return [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def gates_calls(log):
    return [l for l in calls(log) if l.startswith("run_capability_gates")]


def test_all_passing_is_ready(tmp_path):
    repo_root, log = build_repo(
        tmp_path, MISS, {"hit": False, "capability_scenario_report": PASSING_REPORT})
    report = provenance_tracker.check_readiness(repo_root, model="test-model", seed=7)
    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    gc = gates_calls(log)
    assert len(gc) == 1
    assert gc[0] == "run_capability_gates P-FOO " + repr("test-model") + " " + repr(7)
    assert not any(l.startswith("run_capability_scenarios") for l in calls(log))
    assert "P-FOO" in field(report, "capabilities")


def test_failed_scenarios_named_in_order(tmp_path):
    repo_root, log = build_repo(
        tmp_path, MISS, {"hit": False, "capability_scenario_report": FAILING_REPORT})
    report = provenance_tracker.check_readiness(repo_root, model="test-model")
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-FOO-002, CS-FOO-004"
    ]
    assert len(gates_calls(log)) == 1


def test_empty_scenarios_after_gates(tmp_path):
    repo_root, log = build_repo(
        tmp_path, MISS, {"hit": False, "capability_scenario_report": EMPTY_REPORT})
    report = provenance_tracker.check_readiness(repo_root, model="test-model")
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [NO_SCENARIOS_REASON]
    assert len(gates_calls(log)) == 1


def test_hit_short_circuits_gates(tmp_path):
    hit = {"hit": True, "capability_scenario_report": EMPTY_REPORT}
    repo_root, log = build_repo(tmp_path, hit, {"hit": False, "capability_scenario_report": PASSING_REPORT})
    report = provenance_tracker.check_readiness(repo_root, model="test-model")
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [NO_SCENARIOS_REASON]
    assert gates_calls(log) == []
    assert any(l == "check_capability_provenance P-FOO" for l in calls(log))


def test_miss_without_model_needs_fresh_run(tmp_path):
    repo_root, log = build_repo(
        tmp_path, MISS, {"hit": False, "capability_scenario_report": PASSING_REPORT})
    report = provenance_tracker.check_readiness(repo_root, model=None)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: needs a fresh run; pass --model"
    ]
    components = field(report, "components")
    assert "comp-foo" in components
    assert "comp-bar" in components
    assert gates_calls(log) == []