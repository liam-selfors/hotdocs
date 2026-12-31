# hotdocs-criterion: sha256:2a1360a010d7fbbf69e26df1bd6465040d5a9a3f10160ec17ece4f1a0cf6d943
import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"

CHECK_ENV_DIFFERS = {
    "hit": False,
    "reason": "environment differs",
    "capability_scenario_report": None,
    "environment_changes": ["python: python 3.14.6 -> 3.13.9"],
}

REPORT_PASS = {
    "P-FOO": {
        "overall": "pass",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "generated-test", "result": "pass"},
        ],
    }
}

REPORT_FAIL = {
    "P-FOO": {
        "overall": "fail",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "generated-test", "result": "fail"},
            {"id": "CS-FOO-002", "kind": "generated-test", "result": "pass"},
            {"id": "CS-FOO-003", "kind": "compiled", "result": "fail"},
        ],
    }
}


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


S = {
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


LOG_HELPER = (
    "import json\n"
    "def _log(log_path, name, args):\n"
    "    with open(log_path, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps([name, args]) + '\\n')\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(tmp_path, check, rerun_report):
    base = tmp_path.resolve()
    repo_root = base / "repo"
    logs = base / "logs"
    cfg = base / "cfg"
    logs.mkdir(parents=True)
    cfg.mkdir(parents=True)
    log = logs / "calls.log"
    check_file = cfg / "check.json"
    rerun_file = cfg / "rerun.json"
    check_file.write_text(json.dumps(check), encoding="utf-8")
    rerun_file.write_text(json.dumps(rerun_report), encoding="utf-8")

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    hit = {
        "hit": True,
        "reason": None,
        "verification_report": _v("comp-foo"),
        "license_scan": _l("comp-foo"),
        "secret_scan": dict(S),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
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

    pc_src = (
        LOG_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "HIT = " + repr(hit) + "\n"
        + "SEALED_MISS = " + repr(sealed_miss) + "\n"
        + "class _Key:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        + "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        + "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "        self.indirect_code = {}\n"
        + "        self.testing_hash = " + repr("sha256:e") + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    return _Key()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log(LOG, 'check_provenance', [component_id])\n"
        + "    return json.loads(json.dumps(HIT))\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    return dict(SEALED_MISS)\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", pc_src)

    csv_src = (
        LOG_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "CHECK_FILE = " + repr(str(check_file)) + "\n"
        + "RERUN_FILE = " + repr(str(rerun_file)) + "\n"
        + "GATE_VERSION = " + repr("capability_scenario_verifier@5.0.0") + "\n"
        + "class UnknownCapabilityError(ValueError):\n"
        + "    pass\n"
        + "class ModelRequiredError(ValueError):\n"
        + "    pass\n"
        + "def _read(path):\n"
        + "    with open(path, encoding='utf-8') as f:\n"
        + "        return json.load(f)\n"
        + "def check_capability_provenance(capability_id, repo_root):\n"
        + "    _log(LOG, 'check_capability_provenance', [capability_id, str(repo_root)])\n"
        + "    return _read(CHECK_FILE)\n"
        + "def rerun_capability_scenarios(capability_id, repo_root, /):\n"
        + "    _log(LOG, 'rerun_capability_scenarios', [capability_id, str(repo_root)])\n"
        + "    return _read(RERUN_FILE)\n"
        + "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        + "    _log(LOG, 'run_capability_gates', [capability_id, str(repo_root), model])\n"
        + "    return {'hit': False, 'reason': 'content differs', 'capability_scenario_report': {capability_id: {'overall': 'fail', 'scenarios': []}}, 'environment_changes': []}\n"
        + "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        + "    _log(LOG, 'run_capability_scenarios', [list(blast_radius), str(repo_root)])\n"
        + "    return {}\n"
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        csv_src,
    )

    ss_src = (
        LOG_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "S = " + repr(S) + "\n"
        + "def scan(repo_root):\n"
        + "    _log(LOG, 'scan', [str(repo_root)])\n"
        + "    return dict(S)\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    r = dict(S)\n"
        + "    r['scope'] = 'precommit'\n"
        + "    return r\n"
        + "def gate_version(repo_root):\n"
        + "    return 'ss@1'\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", ss_src)

    return repo_root, log


def calls(log, name):
    if not log.exists():
        return []
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry[0] == name:
            out.append(entry[1])
    return out


def clear(log):
    if log.exists():
        log.unlink()


def test_rerun_on_env_drift_pass_is_ready_with_and_without_model(tmp_path):
    repo_root, log = build(tmp_path, CHECK_ENV_DIFFERS, REPORT_PASS)
    expected_entry = dict(CHECK_ENV_DIFFERS)
    expected_entry["rerun"] = {"capability_scenario_report": REPORT_PASS}

    for kwargs in ({}, {"model": "m"}):
        clear(log)
        report = provenance_tracker.check_readiness(
            repo_root, rerun_on_env_drift=True, **kwargs
        )
        assert field(report, "ready") is True, kwargs
        assert list(field(report, "not_ready_reasons")) == [], kwargs
        assert calls(log, "rerun_capability_scenarios") == [
            ["P-FOO", str(repo_root)]
        ], kwargs
        assert calls(log, "run_capability_gates") == [], kwargs
        caps = field(report, "capabilities")
        assert caps["P-FOO"] == expected_entry, kwargs


def test_rerun_on_env_drift_fail_lists_failed_scenarios(tmp_path):
    repo_root, log = build(tmp_path, CHECK_ENV_DIFFERS, REPORT_FAIL)
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) "
        + DASH
        + " scenarios failed when run again here: CS-FOO-001, CS-FOO-003"
    ]
    assert calls(log, "rerun_capability_scenarios") == [["P-FOO", str(repo_root)]]
    assert calls(log, "run_capability_gates") == []


def test_without_rerun_flag_env_drift_gives_hint(tmp_path):
    repo_root, log = build(tmp_path, CHECK_ENV_DIFFERS, REPORT_PASS)
    report = provenance_tracker.check_readiness(repo_root)
    assert calls(log, "rerun_capability_scenarios") == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) "
        + DASH
        + " pass --model for a fresh run, or --rerun-on-env-drift to run its committed tests here"
    ]


def test_other_reason_needs_fresh_run_and_never_reruns(tmp_path):
    check = {
        "hit": False,
        "reason": "content differs",
        "capability_scenario_report": None,
        "environment_changes": [],
    }
    repo_root, log = build(tmp_path, check, REPORT_PASS)
    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)
    assert calls(log, "rerun_capability_scenarios") == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: needs a fresh run; pass --model"
    ]