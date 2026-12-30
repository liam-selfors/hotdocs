# hotdocs-criterion: sha256:ea91bdbcaa098ac8d62ac5468391d9a6d575c7a5365e4796e8aa70e95d44aafb
import copy
import json
from pathlib import Path

import provenance_tracker


# ---------------------------------------------------------------- helpers


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_component(repo, slug):
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: Component " + slug + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# Component " + slug + "\n"
    )
    write(repo / "specs" / "components" / slug / "component.md", text)


def V(cid, **over):
    report = {
        "component_id": cid,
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
    report.update(over)
    return report


def L(cid, **over):
    scan = {
        "component_id": cid,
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
    scan.update(over)
    return scan


def S():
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


def hit(cid, vr=None, ls=None):
    return {
        "hit": True,
        "reason": None,
        "verification_report": vr if vr is not None else V(cid),
        "license_scan": ls if ls is not None else L(cid),
        "secret_scan": S(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def miss(reason):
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


def plant_checker(repo, log, results, key_hash="sha256:h", gate_versions=None):
    if gate_versions is None:
        gate_versions = {"verifier": "v@1"}
    src = (
        "import copy\n"
        + "import json\n"
        + "\n"
        + "LOG = " + repr(str(log)) + "\n"
        + "RESULTS = " + repr(results) + "\n"
        + "KEY_HASH = " + repr(key_hash) + "\n"
        + "KEY_GATES = " + repr(gate_versions) + "\n"
        + "MISS = " + repr(miss("no manifest")) + "\n"
        + "\n"
        + "def _log(entry):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        + "        fh.write(json.dumps(entry) + '\\n')\n"
        + "\n"
        + "class _Key:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = KEY_HASH\n"
        + "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        + "        self.gate_versions = dict(KEY_GATES)\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "        self.indirect_code = {}\n"
        + "        self.testing_hash = 'sha256:e'\n"
        + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        + "    return None\n"
        + "\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        + "    return _Key()\n"
        + "\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    try:\n"
        + "        gv = dict(gate_versions)\n"
        + "    except Exception:\n"
        + "        gv = repr(gate_versions)\n"
        + "    _log({'call': 'check_provenance', 'component_id': component_id,\n"
        + "          'spec_bundle_hash': spec_bundle_hash, 'gate_versions': gv})\n"
        + "    if component_id in RESULTS:\n"
        + "        return copy.deepcopy(RESULTS[component_id])\n"
        + "    return copy.deepcopy(MISS)\n"
        + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        + "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        + "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write(repo / "gen" / "provenance-checker" / "provenance_checker.py", src)


def plant_impact(repo, log, impacted, precondition_error=None):
    src = (
        "import json\n"
        + "\n"
        + "LOG = " + repr(str(log)) + "\n"
        + "IMPACTED = " + repr(impacted) + "\n"
        + "PRECONDITION_ERROR = " + repr(precondition_error) + "\n"
        + "\n"
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        + "        fh.write(json.dumps({'changed_ids': list(changed_ids)}) + '\\n')\n"
        + "    return {'impacted': [dict(e) for e in IMPACTED],\n"
        + "            'precondition_error': PRECONDITION_ERROR}\n"
    )
    write(repo / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def plant_secret_scanner(repo, log):
    src = (
        "LOG = " + repr(str(log)) + "\n"
        + "RESULT = " + repr(S()) + "\n"
        + "\n"
        + "def scan(repo_root):\n"
        + "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        + "        fh.write(str(repo_root) + '\\n')\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'ss@1'\n"
    )
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py", src)


def plant_gate_runner(repo, log):
    src = (
        "with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        + "    fh.write('loaded\\n')\n"
        + "\n"
        + "def run_component_gates(*args, **kwargs):\n"
        + "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        + "        fh.write('called\\n')\n"
        + "    raise RuntimeError('component-gate-runner must never be called')\n"
    )
    write(repo / "gen" / "component-gate-runner" / "component_gate_runner.py", src)


def read_json_lines(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def provenance_calls(log):
    return [e for e in read_json_lines(log) if e.get("call") == "check_provenance"]


def setup(tmp_path):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo.mkdir()
    logs.mkdir()
    (repo / "specs" / "components").mkdir(parents=True)
    return repo, logs


# ---------------------------------------------------------------- scenarios


def test_blast_radius_hit_and_miss_never_calls_gate_runner(tmp_path):
    repo, logs = setup(tmp_path)
    for slug in ("a", "b", "c"):
        make_component(repo, slug)
    checker_log = logs / "checker.log"
    gate_log = logs / "gate_runner.log"
    plant_checker(repo, checker_log, {
        "comp-a": hit("comp-a"),
        "comp-b": miss("no manifest"),
        "comp-c": hit("comp-c"),
    })
    plant_impact(repo, logs / "impact.log", [
        {"component_id": "comp-a", "reason": "direct", "via": None},
        {"component_id": "comp-b", "reason": "transitive-interface", "via": "comp-a"},
    ])
    plant_secret_scanner(repo, logs / "secret.log")
    plant_gate_runner(repo, gate_log)

    report = provenance_tracker.check_readiness(repo, ["comp-a"])

    assert field(report, "scope") == "blast-radius"
    components = field(report, "components")
    assert set(components) == {"comp-a", "comp-b"}
    reasons = field(report, "not_ready_reasons")
    assert any("comp-b" in r for r in reasons), reasons
    assert field(report, "ready") is False
    assert not gate_log.exists(), "component-gate-runner was loaded or called"


def test_precondition_error_checks_nothing(tmp_path):
    repo, logs = setup(tmp_path)
    for slug in ("a", "b"):
        make_component(repo, slug)
    checker_log = logs / "checker.log"
    plant_checker(repo, checker_log, {"comp-a": hit("comp-a"), "comp-b": hit("comp-b")})
    err = "corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    plant_impact(repo, logs / "impact.log", [], err)
    plant_secret_scanner(repo, logs / "secret.log")

    report = provenance_tracker.check_readiness(repo, ["comp-a"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "blast radius unavailable: corpus did not pass spec-linter cleanly: 6 fail-severity finding(s)"
    ]
    assert len(field(report, "components")) == 0
    assert provenance_calls(checker_log) == []


def test_no_changed_ids_checks_whole_corpus(tmp_path):
    repo, logs = setup(tmp_path)
    for slug in ("a", "b"):
        make_component(repo, slug)
    checker_log = logs / "checker.log"
    plant_checker(repo, checker_log, {"comp-a": hit("comp-a"), "comp-b": hit("comp-b")})
    plant_secret_scanner(repo, logs / "secret.log")

    report = provenance_tracker.check_readiness(repo)

    checked = {e["component_id"] for e in provenance_calls(checker_log)}
    assert checked == {"comp-a", "comp-b"}
    assert field(report, "scope") == "whole-corpus"


def test_empty_corpus_without_gen_is_ready(tmp_path):
    repo, logs = setup(tmp_path)
    assert not (repo / "gen").exists()

    report = provenance_tracker.check_readiness(repo)

    assert field(report, "ready") is True
    assert field(report, "scope") == "whole-corpus"
    assert len(field(report, "components")) == 0


def test_failing_verification_report_names_failed_requirements(tmp_path):
    repo, logs = setup(tmp_path)
    make_component(repo, "a")
    checker_log = logs / "checker.log"
    gate_log = logs / "gate_runner.log"
    vr = V("comp-a", overall="fail",
           requirement_results={"R-FOO-001": "pass", "R-FOO-002": "fail"})
    plant_checker(repo, checker_log, {"comp-a": hit("comp-a", vr=vr)})
    plant_secret_scanner(repo, logs / "secret.log")
    plant_gate_runner(repo, gate_log)

    report = provenance_tracker.check_readiness(repo)

    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    own = [r for r in reasons if "comp-a" in r]
    assert own, reasons
    assert any("verification" in r and "R-FOO-002" in r for r in own), own
    assert not any("R-FOO-001" in r for r in own), own
    assert not gate_log.exists(), "component-gate-runner was loaded or called"


def test_blocked_license_scan_is_named(tmp_path):
    repo, logs = setup(tmp_path)
    make_component(repo, "a")
    checker_log = logs / "checker.log"
    plant_checker(repo, checker_log, {
        "comp-a": hit("comp-a", ls=L("comp-a", blocked=True)),
    })
    plant_secret_scanner(repo, logs / "secret.log")

    report = provenance_tracker.check_readiness(repo)

    assert field(report, "ready") is False
    reasons = field(report, "not_ready_reasons")
    own = [r for r in reasons if "comp-a" in r]
    assert any("license_scan" in r for r in own), reasons


def test_key_values_passed_unchanged_to_check_provenance(tmp_path):
    repo, logs = setup(tmp_path)
    for slug in ("a", "b"):
        make_component(repo, slug)
    checker_log = logs / "checker.log"
    plant_checker(
        repo, checker_log,
        {"comp-a": hit("comp-a"), "comp-b": hit("comp-b")},
        key_hash="sha256:k1",
        gate_versions={"verifier": "v@1"},
    )
    plant_secret_scanner(repo, logs / "secret.log")

    provenance_tracker.check_readiness(repo)

    calls = provenance_calls(checker_log)
    assert {e["component_id"] for e in calls} == {"comp-a", "comp-b"}
    for e in calls:
        assert e["spec_bundle_hash"] == "sha256:k1"
        assert e["gate_versions"] == {"verifier": "v@1"}