# hotdocs-criterion: sha256:8cefe4ee9c2ed74fe8b70095bd6447eedf25d780552e5d25cffc5ca6497b6de5
import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"

ENV_CHECK = {
    "hit": False,
    "reason": "environment differs",
    "capability_scenario_report": None,
    "environment_changes": ["python: python 3.14.6 -> 3.13.9"],
}

CONTENT_CHECK = {
    "hit": False,
    "reason": "content differs",
    "capability_scenario_report": None,
    "environment_changes": [],
}

PASS_REPORT = {
    "P-FOO": {
        "overall": "pass",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "generated-test", "result": "pass"},
        ],
    }
}

FAIL_REPORT = {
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md():
    return "\n".join([
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "realizes: [P-FOO]",
        "---",
        "",
        "# Foo",
        "",
        "The foo component.",
        "",
    ])


def _provenance_checker_src():
    passing_hit = {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "requirement_results": {}},
        "license_scan": {"blocked": False},
        "secret_scan": None,
        "environment_changes": [],
    }
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    parts = {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}
    assets = [{
        "kind": "python", "path": ".",
        "definition_sha256": None, "adapter_sha256": "sha256:" + "3" * 64,
        "versions": {"python": "3.14.6"}, "lockfile_sha256": None,
    }]
    lines = [
        "import copy",
        "",
        "_HIT = " + repr(passing_hit),
        "_GATES = " + repr(gate_versions),
        "_PARTS = " + repr(parts),
        "_ASSETS = " + repr(assets),
        "",
        "",
        "class _Key:",
        "    def __init__(self):",
        "        self.spec_bundle_hash = " + repr("sha256:" + "0" * 64),
        "        self.spec_bundle_parts = dict(_PARTS)",
        "        self.gate_versions = dict(_GATES)",
        "        self.assets = copy.deepcopy(_ASSETS)",
        "        self.drivers = []",
        "",
        "",
        "def current_provenance_key(component_id, repo_root):",
        "    return _Key()",
        "",
        "",
        "def current_sealed_key(component_id, repo_root):",
        "    return None",
        "",
        "",
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):",
        "    return copy.deepcopy(_HIT)",
        "",
        "",
        "def check_sealed_provenance(component_id, repo_root):",
        "    return {",
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',",
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,",
        "        'owners': None, 'source_hash': None, 'written_at': None,",
        "    }",
        "",
    ]
    return "\n".join(lines)


def _capability_verifier_src(log_path, cfg_path):
    lines = [
        "import json",
        "",
        "LOG = " + repr(str(log_path)),
        "CFG = " + repr(str(cfg_path)),
        "GATE_VERSION = 'capability_scenario_verifier@5.0.0'",
        "",
        "",
        "class UnknownCapabilityError(ValueError):",
        "    pass",
        "",
        "",
        "class ModelRequiredError(ValueError):",
        "    pass",
        "",
        "",
        "def _cfg():",
        "    with open(CFG, encoding='utf-8') as f:",
        "        return json.load(f)",
        "",
        "",
        "def _log(name, args, kwargs):",
        "    entry = {'fn': name, 'args': [str(a) for a in args],",
        "             'kwargs': dict((k, str(v)) for k, v in kwargs.items())}",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps(entry) + '\\n')",
        "",
        "",
        "def check_capability_provenance(capability_id, repo_root):",
        "    _log('check_capability_provenance', [capability_id, repo_root], {})",
        "    return _cfg()['check']",
        "",
        "",
        "def rerun_capability_scenarios(*args, **kwargs):",
        "    _log('rerun_capability_scenarios', list(args), kwargs)",
        "    return _cfg()['rerun_report']",
        "",
        "",
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):",
        "    _log('run_capability_gates', [capability_id, repo_root], {'model': model, 'seed': seed, 'rerun': rerun})",
        "    return {",
        "        'hit': False, 'reason': 'content differs',",
        "        'capability_scenario_report': {capability_id: {'overall': 'fail', 'scenarios': []}},",
        "        'environment_changes': [],",
        "    }",
        "",
        "",
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):",
        "    _log('run_capability_scenarios', [blast_radius, repo_root], {})",
        "    return {}",
        "",
    ]
    return "\n".join(lines)


def _secret_scanner_src(log_path):
    lines = [
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def scan(repo_root):",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(str(repo_root) + '\\n')",
        "    return {'flagged': False, 'matches': []}",
        "",
        "",
        "def scan_files(paths, repo_root=None):",
        "    return {'scope': 'precommit', 'flagged': False, 'matches': []}",
        "",
        "",
        "def gate_version(repo_root):",
        "    return 'secret_scanner@0.0.0'",
        "",
        "",
        "def propose(repo_root):",
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}",
        "",
    ]
    return "\n".join(lines)


def _setup(tmp_path, check, rerun_report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "capability_calls.log"
    cfg_path = tmp_path / "capability_cfg.json"
    scan_log = tmp_path / "secret_scan.log"
    cfg_path.write_text(json.dumps({"check": check, "rerun_report": rerun_report}), encoding="utf-8")

    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md())
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", _provenance_checker_src())
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        _capability_verifier_src(log_path, cfg_path),
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", _secret_scanner_src(scan_log))
    return repo_root, log_path


def _calls(log_path, name):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["fn"] == name:
                out.append(entry)
    return out


def _reset(log_path):
    if log_path.exists():
        log_path.unlink()


def test_env_drift_rerun_passes_is_ready(tmp_path):
    repo_root, log_path = _setup(tmp_path, ENV_CHECK, PASS_REPORT)

    for kwargs in ({"rerun_on_env_drift": True}, {"rerun_on_env_drift": True, "model": "m"}):
        _reset(log_path)
        report = provenance_tracker.check_readiness(repo_root, **kwargs)

        assert field(report, "ready") is True
        assert list(field(report, "not_ready_reasons")) == []

        reruns = _calls(log_path, "rerun_capability_scenarios")
        assert len(reruns) == 1
        assert len(reruns[0]["args"]) == 2
        assert reruns[0]["kwargs"] == {}
        assert reruns[0]["args"][0] == "P-FOO"
        assert Path(reruns[0]["args"][1]).resolve() == repo_root.resolve()

        assert _calls(log_path, "run_capability_gates") == []

        caps = field(report, "capabilities")
        cap = caps["P-FOO"]
        expected = dict(ENV_CHECK)
        expected["rerun"] = {"capability_scenario_report": PASS_REPORT}
        if isinstance(cap, dict):
            assert set(cap.keys()) == set(expected.keys())
        for key, value in expected.items():
            assert field(cap, key) == value


def test_env_drift_rerun_fails_lists_failed_scenarios(tmp_path):
    repo_root, log_path = _setup(tmp_path, ENV_CHECK, FAIL_REPORT)

    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) " + DASH
        + " scenarios failed when run again here: CS-FOO-001, CS-FOO-003"
    ]


def test_env_drift_without_rerun_flag_or_model(tmp_path):
    repo_root, log_path = _setup(tmp_path, ENV_CHECK, PASS_REPORT)

    report = provenance_tracker.check_readiness(repo_root)

    assert _calls(log_path, "rerun_capability_scenarios") == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: environment differs (python: python 3.14.6 -> 3.13.9) " + DASH
        + " pass --model for a fresh run, or --rerun-on-env-drift to run its committed tests here"
    ]


def test_other_reason_never_reruns(tmp_path):
    repo_root, log_path = _setup(tmp_path, CONTENT_CHECK, PASS_REPORT)

    report = provenance_tracker.check_readiness(repo_root, rerun_on_env_drift=True)

    assert _calls(log_path, "rerun_capability_scenarios") == []
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: needs a fresh run; pass --model"]