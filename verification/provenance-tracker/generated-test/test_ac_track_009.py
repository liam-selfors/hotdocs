# hotdocs-criterion: sha256:f518a5ad04f7609f0caee7854760331d622e257b93e20cf2eaeac943cccca9dc
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DEFAULT_HASH = "sha256:" + "a" * 64
DEFAULT_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
DEFAULT_GATES = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def license_scan(blocked):
    return {
        "component_id": "comp-x",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.9 if blocked else 0.1,
        "block_threshold": 0.7,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def passing_hit():
    return {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "requirement_results": {}},
        "license_scan": license_scan(False),
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def miss():
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def write_component(repo_root, slug):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
    )
    (d / "component.md").write_text(text)


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source)


def provenance_checker_source(log, results, key_hash, key_gates, key_parts):
    return (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "RESULTS = " + repr(results) + "\n"
        "DEFAULT = " + repr(passing_hit()) + "\n"
        "KEY_HASH = " + repr(key_hash) + "\n"
        "KEY_GATES = " + repr(key_gates) + "\n"
        "KEY_PARTS = " + repr(key_parts) + "\n"
        "\n"
        "def _log(rec):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec, default=repr) + '\\n')\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = KEY_HASH\n"
        "        self.spec_bundle_parts = dict(KEY_PARTS)\n"
        "        self.gate_versions = dict(KEY_GATES)\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key', 'component_id': component_id})\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance', 'component_id': component_id,\n"
        "          'spec_bundle_hash': spec_bundle_hash, 'gate_versions': gate_versions,\n"
        "          'spec_bundle_parts': spec_bundle_parts})\n"
        "    return copy.deepcopy(RESULTS.get(component_id, DEFAULT))\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def impact_analyzer_source(log, impacted, precondition_error):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "IMPACTED = " + repr(impacted) + "\n"
        "PRECONDITION_ERROR = " + repr(precondition_error) + "\n"
        "with open(LOG, 'a') as _f:\n"
        "    _f.write(json.dumps({'fn': '<load>'}) + '\\n')\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': 'compute_blast_radius', 'changed_ids': list(changed_ids)}) + '\\n')\n"
        "    return {'impacted': [dict(e) for e in IMPACTED], 'precondition_error': PRECONDITION_ERROR}\n"
    )


def gate_runner_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "def __getattr__(name):\n"
        "    if name.startswith('__'):\n"
        "        raise AttributeError(name)\n"
        "    def _f(*args, **kwargs):\n"
        "        with open(LOG, 'a') as f:\n"
        "            f.write(name + '\\n')\n"
        "        return None\n"
        "    return _f\n"
    )


def secret_scanner_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )


def build(tmp_path, slugs, results=None, key_hash=DEFAULT_HASH, key_gates=None,
          impacted=None, precondition_error=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo_root.mkdir()
    logs.mkdir()
    (repo_root / "specs" / "components").mkdir(parents=True)
    for slug in slugs:
        write_component(repo_root, slug)
    write_module(repo_root, "provenance-checker", provenance_checker_source(
        logs / "provcheck.log", results or {}, key_hash,
        key_gates if key_gates is not None else DEFAULT_GATES, DEFAULT_PARTS))
    write_module(repo_root, "impact-analyzer", impact_analyzer_source(
        logs / "impact.log", impacted or [], precondition_error))
    write_module(repo_root, "component-gate-runner", gate_runner_source(logs / "gate_runner.log"))
    write_module(repo_root, "secret-scanner", secret_scanner_source(logs / "secret.log"))
    return repo_root, logs


def read_json_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def gate_runner_calls(logs):
    p = logs / "gate_runner.log"
    if not p.exists():
        return []
    return [line for line in p.read_text().splitlines() if line.strip()]


def checked_ids(logs):
    return [r["component_id"] for r in read_json_log(logs / "provcheck.log")
            if r["fn"] == "check_provenance"]


def components_of(report):
    comps = field(report, "components")
    return dict(comps) if comps is not None else {}


def test_blast_radius_hit_and_miss(tmp_path):
    repo_root, logs = build(
        tmp_path, ["alpha", "beta", "gamma"],
        results={"comp-alpha": passing_hit(), "comp-beta": miss()},
        impacted=[
            {"component_id": "comp-alpha", "reason": "direct", "via": None},
            {"component_id": "comp-beta", "reason": "transitive-interface", "via": "comp-alpha"},
        ],
    )
    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "scope") == "blast-radius"
    comps = components_of(report)
    assert set(comps.keys()) == {"comp-alpha", "comp-beta"}
    reasons = list(field(report, "not_ready_reasons"))
    assert any("comp-beta" in r for r in reasons), reasons
    assert field(report, "ready") is False
    assert gate_runner_calls(logs) == []
    calls = [r for r in read_json_log(logs / "impact.log") if r["fn"] == "compute_blast_radius"]
    assert len(calls) >= 1


def test_precondition_error_means_scope_unknown(tmp_path):
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    repo_root, logs = build(tmp_path, ["alpha", "beta"], impacted=[], precondition_error=err)
    report = provenance_tracker.check_readiness(repo_root, changed_ids=["comp-alpha"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["blast radius unavailable: " + err]
    assert components_of(report) == {}
    assert checked_ids(logs) == []


def test_no_changed_ids_checks_whole_corpus(tmp_path):
    repo_root, logs = build(tmp_path, ["alpha", "beta", "gamma"])
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "scope") == "whole-corpus"
    expected = {"comp-alpha", "comp-beta", "comp-gamma"}
    assert set(checked_ids(logs)) == expected
    assert set(components_of(report).keys()) == expected
    assert read_json_log(logs / "impact.log") == []
    assert gate_runner_calls(logs) == []


def test_empty_corpus_no_gen_is_ready(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "specs" / "components").mkdir(parents=True)
    assert not (repo_root / "gen").exists()

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert components_of(report) == {}


def test_failing_verification_report_names_failed_rids(tmp_path):
    hit = passing_hit()
    hit["verification_report"] = {
        "overall": "fail",
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
    }
    repo_root, logs = build(tmp_path, ["alpha"], results={"comp-alpha": hit})
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    own = [r for r in reasons if "comp-alpha" in r]
    assert own, reasons
    assert any("verification" in r and "R-FOO-002" in r for r in own), own
    assert not any("R-FOO-001" in r for r in own), own
    assert gate_runner_calls(logs) == []


def test_blocked_license_scan_named(tmp_path):
    hit = passing_hit()
    hit["license_scan"] = license_scan(True)
    repo_root, logs = build(tmp_path, ["alpha"], results={"comp-alpha": hit})
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    own = [r for r in reasons if "comp-alpha" in r]
    assert any("license_scan" in r for r in own), reasons
    assert gate_runner_calls(logs) == []


def test_provenance_key_passed_unchanged(tmp_path):
    repo_root, logs = build(tmp_path, ["alpha", "beta"], key_hash="sha256:k1",
                            key_gates={"verifier": "v@1"})
    provenance_tracker.check_readiness(repo_root)

    calls = [r for r in read_json_log(logs / "provcheck.log") if r["fn"] == "check_provenance"]
    assert {c["component_id"] for c in calls} == {"comp-alpha", "comp-beta"}
    for c in calls:
        assert c["spec_bundle_hash"] == "sha256:k1"
        assert c["gate_versions"] == {"verifier": "v@1"}