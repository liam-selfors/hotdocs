# hotdocs-criterion: sha256:b59fdf195209625b89ff6deb6f660ba538cf01e8e424d977d8bd8bdcfad0a079
"""AC-TRACK-010: check_readiness checks every intersecting capability through
capability-scenario-verifier: check first, a hit short-circuits, a miss with no
model is reported not ready, otherwise run_capability_gates decides it."""

import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


PROVENANCE_CHECKER_SOURCE = (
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
    "def current_sealed_key(component_id, repo_root):\n"
    "    return None\n"
    "\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    return _Key()\n"
    "\n"
    "\n"
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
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
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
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


CAPABILITY_VERIFIER_BODY = (
    "import copy\n"
    "import json\n"
    "\n"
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
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "\n"
    "def check_capability_provenance(capability_id, repo_root):\n"
    "    _log({'call': 'check', 'capability_id': capability_id, 'repo_root': str(repo_root)})\n"
    "    return copy.deepcopy(CHECK_RESULT)\n"
    "\n"
    "\n"
    "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
    "    _log({'call': 'gates', 'capability_id': capability_id, 'repo_root': str(repo_root),\n"
    "          'model': model, 'seed': seed, 'llm_backend': repr(llm_backend), 'rerun': rerun})\n"
    "    return copy.deepcopy(GATES_RESULT)\n"
    "\n"
    "\n"
    "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'run_capability_scenarios'})\n"
    "    return {}\n"
    "\n"
    "\n"
    "def rerun_capability_scenarios(capability_id, repo_root):\n"
    "    _log({'call': 'rerun_capability_scenarios', 'capability_id': capability_id})\n"
    "    return {capability_id: {'overall': 'pass', 'scenarios': []}}\n"
)


SECRET_SCANNER_BODY = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def scan(repo_root):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(str(repo_root) + '\\n')\n"
    "    return {'flagged': False, 'matches': []}\n"
    "\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return {'flagged': False, 'matches': []}\n"
    "\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


def component_md(slug, realizes):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + " component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
    )
    if realizes:
        text += "realizes: [" + ", ".join(realizes) + "]\n"
    text += "---\n\n# " + slug.capitalize() + "\n\nA fixture component.\n"
    return text


def passing_gates_result():
    return {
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


def miss_check_result():
    return {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": None,
        "environment_changes": [],
    }


def build(tmp_path, check_result, gates_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    cap_log = logs / "capability.log"
    scan_log = logs / "scan.log"

    write(repo_root / "specs" / "components" / "foo" / "component.md", component_md("foo", ["P-FOO"]))
    write(repo_root / "specs" / "components" / "bar" / "component.md", component_md("bar", None))

    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", PROVENANCE_CHECKER_SOURCE)
    write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        "LOG = " + repr(str(cap_log)) + "\n"
        + "CHECK_RESULT = " + repr(check_result) + "\n"
        + "GATES_RESULT = " + repr(gates_result) + "\n"
        + CAPABILITY_VERIFIER_BODY,
    )
    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "LOG = " + repr(str(scan_log)) + "\n" + SECRET_SCANNER_BODY,
    )
    return repo_root, cap_log


def read_log(path):
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def gates_calls(path):
    return [e for e in read_log(path) if e.get("call") == "gates"]


def check_calls(path):
    return [e for e in read_log(path) if e.get("call") == "check"]


def test_passing_capability_run_makes_ready(tmp_path):
    gates = passing_gates_result()
    repo_root, cap_log = build(tmp_path, miss_check_result(), gates)

    report = provenance_tracker.check_readiness(repo_root, model="m", seed=0, llm_backend=None)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []

    calls = gates_calls(cap_log)
    assert len(calls) == 1
    assert calls[0]["capability_id"] == "P-FOO"
    assert calls[0]["model"] == "m"
    assert calls[0]["seed"] == 0
    assert calls[0]["llm_backend"] == repr(None)
    assert calls[0]["rerun"] is False
    assert [e["capability_id"] for e in check_calls(cap_log)] == ["P-FOO"]

    caps = field(report, "capabilities")
    assert field(field(caps, "P-FOO"), "capability_scenario_report") == gates["capability_scenario_report"]


def test_failing_scenarios_named_in_one_entry(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": {
            "P-FOO": {
                "overall": "fail",
                "scenarios": [
                    {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"},
                    {"id": "CS-FOO-002", "kind": "llm-judge", "result": "fail"},
                    {"id": "CS-FOO-003", "kind": "llm-judge", "result": "skipped"},
                    {"id": "CS-FOO-004", "kind": "generated-test", "result": "fail"},
                ],
            }
        },
        "environment_changes": [],
    }
    repo_root, cap_log = build(tmp_path, miss_check_result(), gates)

    report = provenance_tracker.check_readiness(repo_root, model="m", seed=0, llm_backend=None)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-FOO-002, CS-FOO-004"
    ]
    assert len(gates_calls(cap_log)) == 1


def test_empty_scenarios_after_run(tmp_path):
    gates = {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": {"P-FOO": {"overall": "fail", "scenarios": []}},
        "environment_changes": [],
    }
    repo_root, cap_log = build(tmp_path, miss_check_result(), gates)

    report = provenance_tracker.check_readiness(repo_root, model="m", seed=0, llm_backend=None)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
    ]
    assert len(gates_calls(cap_log)) == 1


def test_hit_short_circuits_run_capability_gates(tmp_path):
    check = {
        "hit": True,
        "reason": None,
        "capability_scenario_report": {"P-FOO": {"overall": "fail", "scenarios": []}},
        "environment_changes": [],
    }
    repo_root, cap_log = build(tmp_path, check, passing_gates_result())

    report = provenance_tracker.check_readiness(repo_root, model="m", seed=0, llm_backend=None)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
    ]
    assert [e["capability_id"] for e in check_calls(cap_log)] == ["P-FOO"]
    assert gates_calls(cap_log) == []


def test_miss_without_model_is_not_ready_and_never_runs(tmp_path):
    repo_root, cap_log = build(tmp_path, miss_check_result(), passing_gates_result())

    report = provenance_tracker.check_readiness(repo_root, model=None)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == ["P-FOO: needs a fresh run; pass --model"]
    components = field(report, "components")
    assert "comp-foo" in components
    assert "comp-bar" in components
    assert gates_calls(cap_log) == []