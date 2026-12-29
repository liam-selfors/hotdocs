# hotdocs-criterion: sha256:a2ad49c301c08add87eda566193f97618d37dfde9f65ce7a8fd3326e3f8ccf8a
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PROVENANCE_CHECKER_SRC = (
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
    "def _v(cid):\n"
    "    return {\n"
    "        'component_id': cid,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
    "\n"
    "def _l(cid):\n"
    "    return {\n"
    "        'component_id': cid,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "\n"
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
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
    "    return {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': _v(component_id),\n"
    "        'license_scan': _l(component_id),\n"
    "        'secret_scan': _s(),\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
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


def _secret_scanner_src(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )


def _capability_verifier_src(log_path, check_result, gates_result):
    return (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CHECK = " + repr(check_result) + "\n"
        "GATES = " + repr(gates_result) + "\n"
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
        "def _log(line):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log('check ' + capability_id)\n"
        "    return copy.deepcopy(CHECK)\n"
        "\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log('gates ' + repr((capability_id, str(repo_root), model, seed, llm_backend is None, rerun)))\n"
        "    return copy.deepcopy(GATES)\n"
        "\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log('scenarios')\n"
        "    return {}\n"
        "\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    _log('rerun ' + capability_id)\n"
        "    return {}\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, realizes):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + slug.capitalize() + " component",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
    ]
    if realizes:
        lines.append("realizes: [" + ", ".join(realizes) + "]")
    lines.append("---")
    lines.append("")
    lines.append("# " + slug)
    lines.append("")
    _write(repo_root / "specs" / "components" / slug / "component.md", "\n".join(lines) + "\n")


def _setup(tmp_path, check_result, gates_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True)
    repo_root.mkdir()
    cap_log = logs / "capability.log"
    scan_log = logs / "scan.log"
    _component(repo_root, "foo", ["P-FOO"])
    _component(repo_root, "bar", [])
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", PROVENANCE_CHECKER_SRC)
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", _secret_scanner_src(scan_log))
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        _capability_verifier_src(cap_log, check_result, gates_result),
    )
    return repo_root, cap_log


def _cap_lines(cap_log):
    if not cap_log.exists():
        return []
    return [line for line in cap_log.read_text(encoding="utf-8").splitlines() if line]


def _gates_calls(cap_log):
    return [line for line in _cap_lines(cap_log) if line.startswith("gates ")]


MISS = {
    "hit": False,
    "reason": "no record",
    "capability_scenario_report": None,
    "environment_changes": [],
}

FAILING_REPORT = {
    "P-FOO": {
        "overall": "fail",
        "scenarios": [
            {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "CS-FOO-002", "kind": "llm-judge", "result": "fail"},
            {"id": "CS-FOO-003", "kind": "llm-judge", "result": "skipped"},
            {"id": "CS-FOO-004", "kind": "generated-test", "result": "fail"},
        ],
    }
}

EMPTY_REPORT = {"P-FOO": {"overall": "fail", "scenarios": []}}

NO_SCENARIOS_REASON = (
    "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
)


def test_passing_capability_run_makes_ready(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": {
            "P-FOO": {
                "overall": "pass",
                "scenarios": [{"id": "CS-FOO-001", "kind": "compiled", "result": "pass"}],
            }
        },
        "environment_changes": [],
    }
    repo_root, cap_log = _setup(tmp_path, MISS, gates)
    report = provenance_tracker.check_readiness(repo_root, model="m")
    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    calls = _gates_calls(cap_log)
    assert len(calls) == 1
    assert calls[0] == "gates " + repr(("P-FOO", str(repo_root), "m", 0, True, False))


def test_failing_capability_scenarios_listed(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": FAILING_REPORT,
        "environment_changes": [],
    }
    repo_root, cap_log = _setup(tmp_path, MISS, gates)
    report = provenance_tracker.check_readiness(repo_root, model="m")
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-FOO-002, CS-FOO-004"
    ]
    assert len(_gates_calls(cap_log)) == 1


def test_empty_scenarios_after_run(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": EMPTY_REPORT,
        "environment_changes": [],
    }
    repo_root, cap_log = _setup(tmp_path, MISS, gates)
    report = provenance_tracker.check_readiness(repo_root, model="m")
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [NO_SCENARIOS_REASON]
    assert len(_gates_calls(cap_log)) == 1


def test_hit_with_empty_scenarios_short_circuits(tmp_path):
    hit = {
        "hit": True,
        "reason": None,
        "capability_scenario_report": EMPTY_REPORT,
        "environment_changes": [],
    }
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": {"P-FOO": {"overall": "pass", "scenarios": []}},
        "environment_changes": [],
    }
    repo_root, cap_log = _setup(tmp_path, hit, gates)
    report = provenance_tracker.check_readiness(repo_root, model="m")
    assert list(field(report, "not_ready_reasons")) == [NO_SCENARIOS_REASON]
    assert _gates_calls(cap_log) == []
    assert "check P-FOO" in _cap_lines(cap_log)


def test_miss_without_model_needs_fresh_run(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": {"P-FOO": {"overall": "pass", "scenarios": []}},
        "environment_changes": [],
    }
    repo_root, cap_log = _setup(tmp_path, MISS, gates)
    report = provenance_tracker.check_readiness(repo_root, model=None)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: needs a fresh run; pass --model"]
    components = field(report, "components")
    assert "comp-foo" in components
    assert "comp-bar" in components
    assert _gates_calls(cap_log) == []