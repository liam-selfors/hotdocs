# hotdocs-criterion: sha256:718b451767de21a7b6cd7c613848b55a16f480bdba86bb90debc4cddaf3ff8ed
import copy
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _miss(reason):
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(repo_root, slug):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / slug / "component.md", text)


def _plant_provenance_checker(repo_root, log_path, results):
    src = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULTS = " + repr(results) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = " + repr({}) + "\n"
        "        self.testing_hash = " + repr("sha256:e") + "\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return copy.deepcopy(RESULTS[component_id])\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'sealed': False,\n"
        "        'reason': 'not_sealed',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'owners': None,\n"
        "        'source_hash': None,\n"
        "        'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _plant_impact_analyzer(repo_root, log_path, report):
    src = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('compute_blast_radius ' + ','.join(changed_ids) + '\\n')\n"
        "    return copy.deepcopy(REPORT)\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def _plant_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return " + repr({"flagged": False, "matches": []}) + "\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def _plant_capability_verifier(repo_root, log_path):
    hit = {
        "hit": True,
        "reason": None,
        "capability_scenario_report": {"P-NONE": {"overall": "pass", "scenarios": []}},
        "environment_changes": [],
    }
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = " + repr("capability_scenario_verifier@5.0.0") + "\n"
        "HIT = " + repr(hit) + "\n"
        "\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios')\n"
        "    return {}\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance ' + str(capability_id))\n"
        "    return dict(HIT)\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log('run_capability_gates ' + str(capability_id))\n"
        "    return dict(HIT)\n"
        "\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    _log('rerun_capability_scenarios ' + str(capability_id))\n"
        "    return {}\n"
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        src,
    )


def _setup(tmp_path, results):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True)
    repo_root.mkdir(parents=True)
    _component_md(repo_root, "foo")
    _component_md(repo_root, "bar")
    report = {
        "impacted": [
            {"component_id": "comp-foo", "reason": "direct", "via": None},
            {"component_id": "comp-bar", "reason": "transitive-interface", "via": "comp-foo"},
        ],
        "precondition_error": None,
    }
    _plant_provenance_checker(repo_root, logs / "checker.log", results)
    _plant_impact_analyzer(repo_root, logs / "impact.log", report)
    _plant_secret_scanner(repo_root, logs / "secret.log")
    _plant_capability_verifier(repo_root, logs / "capability.log")
    return repo_root, logs


def _lines(path):
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def test_dict_shaped_hits_and_impacted_entries_are_read_without_attribute_error(tmp_path):
    results = {"comp-foo": _hit("comp-foo"), "comp-bar": _hit("comp-bar")}
    repo_root, logs = _setup(tmp_path, results)

    try:
        report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure under test
        pytest.fail("check_readiness raised AttributeError on dict-shaped values: " + repr(exc))

    impact_lines = _lines(logs / "impact.log")
    assert impact_lines, "impact-analyzer stand-in was never called"
    assert any("comp-foo" in line for line in impact_lines)

    checked = [line for line in _lines(logs / "checker.log") if line.startswith("check_provenance ")]
    assert "check_provenance comp-foo" in checked
    assert "check_provenance comp-bar" in checked

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components.keys()) == {"comp-foo", "comp-bar"}
    assert components["comp-foo"] == results["comp-foo"]
    assert components["comp-bar"] == results["comp-bar"]
    assert field(report, "not_ready_reasons") == []
    assert field(report, "ready") is True
    assert field(report, "notes") == []
    assert field(report, "secret_scan") == {"flagged": False, "matches": []}
    assert _lines(logs / "secret.log") == [str(repo_root)]


def test_dict_shaped_miss_is_read_as_a_miss_without_attribute_error(tmp_path):
    results = {"comp-foo": _hit("comp-foo"), "comp-bar": _miss("no manifest")}
    repo_root, logs = _setup(tmp_path, results)

    try:
        report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-foo"])
    except AttributeError as exc:  # pragma: no cover - the failure under test
        pytest.fail("check_readiness raised AttributeError on dict-shaped values: " + repr(exc))

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components.keys()) == {"comp-foo", "comp-bar"}
    assert components["comp-foo"] == results["comp-foo"]
    assert components["comp-bar"] == results["comp-bar"]
    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    assert any("comp-bar" in r for r in reasons)
    assert not any(r.startswith("comp-foo") for r in reasons)