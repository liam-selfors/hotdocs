# hotdocs-criterion: sha256:973123a9c17f8a42cc311f0ba03fba5239673844292f35666679473811ed0261
"""AC-TRACK-009: check_readiness scope, routing through provenance-checker,
reasons for failing hits, and never calling component-gate-runner."""

import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DEFAULT_HASH = "sha256:" + "a" * 64
DEFAULT_GATES = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

PASSING_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {"overall": "pass", "requirement_results": {}},
    "license_scan": {"blocked": False},
    "secret_scan": None,
    "environment_changes": [],
}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_component(repo_root, slug):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Fixture " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# Fixture " + slug + "\n"
        "\n"
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / slug / "component.md", text)


def _log_helper_source(log_path):
    return (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
        "\n"
    )


def _write_provenance_checker(repo_root, log_path, results=None,
                              key_hash=DEFAULT_HASH, key_gates=None):
    if results is None:
        results = {}
    if key_gates is None:
        key_gates = DEFAULT_GATES
    parts = {"spec": key_hash, "dependency_code": "sha256:" + "b" * 64}
    assets = [{
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "c" * 64,
        "versions": {"python": "3.12.0"},
        "lockfile_sha256": None,
    }]
    sealed_miss = {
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
    src = (
        _log_helper_source(log_path)
        + "RESULTS = " + repr(results) + "\n"
        + "DEFAULT = " + repr(PASSING_HIT) + "\n"
        + "KEY_HASH = " + repr(key_hash) + "\n"
        + "KEY_GATES = " + repr(dict(key_gates)) + "\n"
        + "KEY_PARTS = " + repr(parts) + "\n"
        + "KEY_ASSETS = " + repr(assets) + "\n"
        + "SEALED_MISS = " + repr(sealed_miss) + "\n"
        + "\n"
        + "class ProvenanceKey:\n"
        + "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
        + "        self.spec_bundle_hash = spec_bundle_hash\n"
        + "        self.spec_bundle_parts = spec_bundle_parts\n"
        + "        self.gate_versions = gate_versions\n"
        + "        self.assets = assets\n"
        + "        self.drivers = drivers\n"
        + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'fn': 'current_sealed_key', 'component_id': str(component_id)})\n"
        + "    return None\n"
        + "\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'fn': 'current_provenance_key', 'component_id': str(component_id)})\n"
        + "    return ProvenanceKey(KEY_HASH, dict(KEY_PARTS), dict(KEY_GATES), copy.deepcopy(KEY_ASSETS), [])\n"
        + "\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log({'fn': 'check_provenance', 'component_id': str(component_id),\n"
        + "          'spec_bundle_hash': spec_bundle_hash,\n"
        + "          'gate_versions': gate_versions,\n"
        + "          'gate_versions_is_dict': isinstance(gate_versions, dict)})\n"
        + "    return copy.deepcopy(RESULTS.get(component_id, DEFAULT))\n"
        + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log({'fn': 'check_sealed_provenance', 'component_id': str(component_id)})\n"
        + "    return copy.deepcopy(SEALED_MISS)\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_impact_analyzer(repo_root, log_path, report):
    src = (
        _log_helper_source(log_path)
        + "REPORT = " + repr(report) + "\n"
        + "\n"
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        + "    _log({'fn': 'compute_blast_radius', 'changed_ids': list(changed_ids)})\n"
        + "    return copy.deepcopy(REPORT)\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def _write_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def _write_gate_runner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _note(what):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(what + '\\n')\n"
        "\n"
        "_note('loaded')\n"
        "\n"
        "def __getattr__(name):\n"
        "    _note('getattr ' + name)\n"
        "    def _called(*args, **kwargs):\n"
        "        _note('called ' + name)\n"
        "        return None\n"
        "    return _called\n"
    )
    _write(repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py", src)


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _setup(tmp_path, slugs, results=None, key_hash=DEFAULT_HASH, key_gates=None, impact_report=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (repo_root / "specs" / "components").mkdir(parents=True, exist_ok=True)
    for slug in slugs:
        _write_component(repo_root, slug)
    paths = {
        "pc": logs / "provenance_checker.log",
        "ia": logs / "impact_analyzer.log",
        "ss": logs / "secret_scanner.log",
        "gr": logs / "gate_runner.log",
    }
    _write_provenance_checker(repo_root, paths["pc"], results=results,
                              key_hash=key_hash, key_gates=key_gates)
    if impact_report is not None:
        _write_impact_analyzer(repo_root, paths["ia"], impact_report)
    _write_secret_scanner(repo_root, paths["ss"])
    _write_gate_runner(repo_root, paths["gr"])
    return repo_root, paths


def _gate_runner_untouched(path):
    return (not path.exists()) or path.read_text(encoding="utf-8").strip() == ""


def _check_calls(paths):
    return [e for e in _read_log(paths["pc"]) if e.get("fn") == "check_provenance"]


def test_blast_radius_scope_with_hit_and_miss(tmp_path):
    report_in = {
        "impacted": [
            {"component_id": "comp-alpha", "reason": "direct", "via": None},
            {"component_id": "comp-beta", "reason": "transitive-interface", "via": "comp-alpha"},
        ],
        "precondition_error": None,
    }
    repo_root, paths = _setup(
        tmp_path, ["alpha", "beta", "gamma"],
        results={"comp-alpha": PASSING_HIT, "comp-beta": MISS},
        impact_report=report_in,
    )

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components) == {"comp-alpha", "comp-beta"}
    assert len(components) == 2
    reasons = field(report, "not_ready_reasons")
    assert any("comp-beta" in r for r in reasons), reasons
    assert field(report, "ready") is False
    assert _gate_runner_untouched(paths["gr"])


def test_precondition_error_means_scope_unknown(tmp_path):
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    repo_root, paths = _setup(
        tmp_path, ["alpha", "beta"],
        impact_report={"impacted": [], "precondition_error": err},
    )

    report = provenance_tracker.check_readiness(repo_root, ["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert len(field(report, "components")) == 0
    assert _check_calls(paths) == []


def test_no_changed_ids_checks_whole_corpus(tmp_path):
    repo_root, paths = _setup(tmp_path, ["alpha", "beta", "gamma"])

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    checked = {e["component_id"] for e in _check_calls(paths)}
    assert checked == {"comp-alpha", "comp-beta", "comp-gamma"}
    assert set(field(report, "components")) == {"comp-alpha", "comp-beta", "comp-gamma"}


def test_empty_corpus_without_gen_uses_tool_checker_and_is_ready(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert len(field(report, "components")) == 0


def test_failing_verification_report_names_failed_requirements(tmp_path):
    failing_hit = dict(PASSING_HIT)
    failing_hit["verification_report"] = {
        "overall": "fail",
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
    }
    repo_root, paths = _setup(tmp_path, ["alpha"], results={"comp-alpha": failing_hit})

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = [r for r in field(report, "not_ready_reasons") if "comp-alpha" in r]
    assert reasons, field(report, "not_ready_reasons")
    entry = next((r for r in reasons if "verification" in r), None)
    assert entry is not None, reasons
    assert "R-FOO-002" in entry
    assert "R-FOO-001" not in entry
    assert _gate_runner_untouched(paths["gr"])


def test_blocked_license_scan_is_named(tmp_path):
    blocked_hit = dict(PASSING_HIT)
    blocked_hit["license_scan"] = {"blocked": True}
    repo_root, paths = _setup(tmp_path, ["alpha"], results={"comp-alpha": blocked_hit})

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = [r for r in field(report, "not_ready_reasons") if "comp-alpha" in r]
    assert any("license_scan" in r for r in reasons), field(report, "not_ready_reasons")


def test_provenance_key_passed_unchanged_to_check_provenance(tmp_path):
    repo_root, paths = _setup(
        tmp_path, ["alpha", "beta"],
        key_hash="sha256:k1", key_gates={"verifier": "v@1"},
    )

    provenance_tracker.check_readiness(repo_root)

    calls = _check_calls(paths)
    assert {c["component_id"] for c in calls} == {"comp-alpha", "comp-beta"}
    for c in calls:
        assert c["spec_bundle_hash"] == "sha256:k1"
        assert c["gate_versions"] == {"verifier": "v@1"}
        assert c["gate_versions_is_dict"] is True