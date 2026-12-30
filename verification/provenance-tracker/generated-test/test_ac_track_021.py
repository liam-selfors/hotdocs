# hotdocs-criterion: sha256:910fd621b6cf257e5b7f749004d838d720456464a2ea567f11da2b2401a05ce6
import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"
CHANGES = "python: python 3.14.6 -> 3.13.9"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(value, keys):
    if isinstance(value, dict):
        return dict(value)
    return {k: getattr(value, k) for k in keys}


V = {
    "component_id": "comp-foo",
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

L = {
    "component_id": "comp-foo",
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

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": V,
    "license_scan": L,
    "secret_scan": S,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

ENV_CHECK = {
    "hit": False,
    "reason": "environment differs",
    "capability_scenario_report": None,
    "environment_changes": [CHANGES],
}

PASS_R = {
    "P-FOO": {
        "overall": "pass",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "generated-test", "result": "pass"},
        ],
    }
}

FAIL_R = {
    "P-FOO": {
        "overall": "fail",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "generated-test", "result": "fail"},
            {"id": "CS-FOO-002", "kind": "generated-test", "result": "pass"},
            {"id": "CS-FOO-003", "kind": "compiled", "result": "fail"},
        ],
    }
}


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "realizes: [P-FOO]\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "The foo component.\n"
)


def _provenance_checker_source(hit):
    return (
        "import copy\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "\n"
        "_HIT = " + repr(hit) + "\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return copy.deepcopy(_HIT)\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def _capability_verifier_source(log_path, cfg_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CFG = " + repr(str(cfg_path)) + "\n"
        "GATE_VERSION = 'capability_scenario_verifier@5.0.0'\n"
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
        "def _log(name, args):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'name': name, 'args': [str(a) for a in args]}) + '\\n')\n"
        "\n"
        "\n"
        "def _cfg():\n"
        "    with open(CFG, encoding='utf-8') as f:\n"
        "        return json.load(f)\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('run_capability_scenarios', [blast_radius, repo_root])\n"
        "    return {cid: {'overall': 'fail', 'scenarios': []} for cid in []}\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check_capability_provenance', [capability_id, repo_root])\n"
        "    return _cfg()['check']\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log('run_capability_gates', [capability_id, repo_root, model, seed, llm_backend, rerun])\n"
        "    return {'hit': False, 'reason': 'content differs',\n"
        "            'capability_scenario_report': {capability_id: {'overall': 'fail', 'scenarios': []}},\n"
        "            'environment_changes': []}\n"
        "\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    _log('rerun_capability_scenarios', [capability_id, repo_root])\n"
        "    return _cfg()['rerun']\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )


def make_repo(tmp_path, check_result, rerun_report):
    repo = tmp_path / "repo"
    comp = repo / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")

    log = tmp_path / "capability_calls.log"
    scan_log = tmp_path / "secret_scan.log"
    cfg = tmp_path / "capability_cfg.json"
    cfg.write_text(json.dumps({"check": check_result, "rerun": rerun_report}), encoding="utf-8")

    pc = repo / "gen" / "provenance-checker"
    pc.mkdir(parents=True)
    (pc / "provenance_checker.py").write_text(_provenance_checker_source(HIT), encoding="utf-8")

    csv = repo / "gen" / "capability-scenario-verifier"
    csv.mkdir(parents=True)
    (csv / "capability_scenario_verifier.py").write_text(
        _capability_verifier_source(log, cfg), encoding="utf-8"
    )

    ss = repo / "gen" / "secret-scanner"
    ss.mkdir(parents=True)
    (ss / "secret_scanner.py").write_text(_secret_scanner_source(scan_log), encoding="utf-8")

    return repo, log


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_named(log, name):
    return [c for c in read_calls(log) if c["name"] == name]


def test_rerun_on_env_drift_passing_report_is_ready(tmp_path):
    repo, log = make_repo(tmp_path, ENV_CHECK, PASS_R)
    expected_entry = dict(ENV_CHECK)
    expected_entry["rerun"] = {"capability_scenario_report": PASS_R}

    for kwargs in ({"rerun_on_env_drift": True}, {"rerun_on_env_drift": True, "model": "m"}):
        if log.exists():
            log.unlink()
        report = provenance_tracker.check_readiness(repo, **kwargs)

        assert field(report, "ready") is True, kwargs
        assert list(field(report, "not_ready_reasons")) == [], kwargs

        reruns = calls_named(log, "rerun_capability_scenarios")
        assert len(reruns) == 1, (kwargs, read_calls(log))
        assert reruns[0]["args"] == ["P-FOO", str(repo)], kwargs

        assert calls_named(log, "run_capability_gates") == [], kwargs

        caps = field(report, "capabilities")
        entry = caps["P-FOO"]
        assert as_plain(entry, list(expected_entry.keys())) == expected_entry, kwargs


def test_rerun_on_env_drift_failing_report_lists_failed_scenarios(tmp_path):
    repo, log = make_repo(tmp_path, ENV_CHECK, FAIL_R)
    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (" + CHANGES + ") " + DASH
        + " scenarios failed when run again here: CS-FOO-001, CS-FOO-003"
    ]
    assert len(calls_named(log, "rerun_capability_scenarios")) == 1
    assert calls_named(log, "run_capability_gates") == []


def test_env_drift_without_rerun_flag_or_model(tmp_path):
    repo, log = make_repo(tmp_path, ENV_CHECK, PASS_R)
    report = provenance_tracker.check_readiness(repo)

    assert calls_named(log, "rerun_capability_scenarios") == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (" + CHANGES + ") " + DASH
        + " pass --model for a fresh run, or --rerun-on-env-drift to run its committed tests here"
    ]


def test_other_reason_never_reruns(tmp_path):
    check = {
        "hit": False,
        "reason": "content differs",
        "capability_scenario_report": None,
        "environment_changes": [],
    }
    repo, log = make_repo(tmp_path, check, PASS_R)
    report = provenance_tracker.check_readiness(repo, rerun_on_env_drift=True)

    assert calls_named(log, "rerun_capability_scenarios") == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: needs a fresh run; pass --model"]