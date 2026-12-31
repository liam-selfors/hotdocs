# hotdocs-criterion: sha256:5c7b2488b8327bc044e86df5b956fc062d626a9ed133d08cf47476f062138b97
# AC-TRACK-022: check_readiness's rerun list and main's --rerun flag (R-TRACK-020)

import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def read_log(path):
    path = Path(path)
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(slug, title, capability):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + capability + "]\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "A fixture component realizing " + capability + ".\n"
    )


LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
)


def provenance_checker_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _Key()\n"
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
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance', 'component_id': component_id})\n"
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


def capability_verifier_source(log_path, gates_fail):
    gates_result = "'fail'" if gates_fail else "'pass'"
    gates_scenario = (
        "{'id': 'CS-1', 'kind': 'compiled', 'result': 'fail', 'reason': 'test failed'}"
        if gates_fail
        else "{'id': 'CS-1', 'kind': 'compiled', 'result': 'pass'}"
    )
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "GATE_VERSION = 'capability_scenario_verifier@5.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "def _pass_report(capability_id):\n"
        "    return {capability_id: {'overall': 'pass', 'scenarios': [\n"
        "        {'id': 'CS-1', 'kind': 'compiled', 'result': 'pass'}]}}\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log({'fn': 'check_capability_provenance', 'capability_id': capability_id,\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'capability_scenario_report': _pass_report(capability_id),\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log({'fn': 'run_capability_gates', 'capability_id': capability_id,\n"
        "          'repo_root': str(repo_root), 'model': model, 'seed': seed,\n"
        "          'llm_backend_is_none': llm_backend is None, 'rerun': rerun})\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': None,\n"
        "        'capability_scenario_report': {capability_id: {'overall': " + gates_result + ", 'scenarios': [\n"
        "            " + gates_scenario + "]}},\n"
        "        'environment_changes': [],\n"
        "    }\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'run_capability_scenarios'})\n"
        "    return {}\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    _log({'fn': 'rerun_capability_scenarios', 'capability_id': capability_id})\n"
        "    return _pass_report(capability_id)\n"
    )


def secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "def _s():\n"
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
        "def scan(repo_root):\n"
        "    _log({'fn': 'scan', 'repo_root': str(repo_root)})\n"
        "    return _s()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    result = _s()\n"
        "    result['scope'] = 'precommit'\n"
        "    return result\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def impact_analyzer_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log({'fn': 'compute_blast_radius', 'changed_ids': list(changed_ids)})\n"
        "    return {'impacted': [{'component_id': 'comp-foo', 'reason': 'direct', 'via': None}],\n"
        "            'precondition_error': None}\n"
    )


def build(tmp_path, gates_fail=False, impact=False):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md("foo", "Foo", "P-FOO"))
    write(repo_root / "specs" / "components" / "bar" / "component.md",
          component_md("bar", "Bar", "P-BAR"))
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
          provenance_checker_source(logs / "provenance_checker.log"))
    write(repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
          capability_verifier_source(logs / "capability.log", gates_fail))
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
          secret_scanner_source(logs / "secret_scanner.log"))
    if impact:
        write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
              impact_analyzer_source(logs / "impact.log"))
    return repo_root, logs


def calls(logs, fn):
    return [e for e in read_log(logs / "capability.log") if e["fn"] == fn]


def test_rerun_whole_corpus_runs_gates_for_named_capability_only(tmp_path):
    repo_root, logs = build(tmp_path)

    report = provenance_tracker.check_readiness(repo_root, model="m", seed=3, rerun=["P-FOO"])

    assert field(report, "ready") is True

    gates = calls(logs, "run_capability_gates")
    assert len(gates) == 1
    g = gates[0]
    assert g["capability_id"] == "P-FOO"
    assert g["repo_root"] == str(repo_root)
    assert g["model"] == "m"
    assert g["seed"] == 3
    assert g["llm_backend_is_none"] is True
    assert g["rerun"] is True

    checked = [e["capability_id"] for e in calls(logs, "check_capability_provenance")]
    assert checked == ["P-BAR"]


def test_rerun_capability_outside_blast_radius_is_still_run(tmp_path):
    repo_root, logs = build(tmp_path, impact=True)

    provenance_tracker.check_readiness(repo_root, ["comp-foo"], model="m", rerun=["P-BAR"])

    gates = calls(logs, "run_capability_gates")
    assert len(gates) == 1
    assert gates[0]["capability_id"] == "P-BAR"
    assert gates[0]["rerun"] is True

    checked = [e["capability_id"] for e in calls(logs, "check_capability_provenance")]
    assert checked == ["P-FOO"]


def test_rerun_failing_scenarios_reported(tmp_path):
    repo_root, logs = build(tmp_path, gates_fail=True)

    report = provenance_tracker.check_readiness(repo_root, model="m", rerun=["P-FOO"])

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-1"
    ]


def _recording_check_readiness(received):
    def fake(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
             *, rerun_on_env_drift=False, rerun=None):
        received.append({
            "repo_root": repo_root,
            "changed_ids": changed_ids,
            "model": model,
            "seed": seed,
            "rerun_on_env_drift": rerun_on_env_drift,
            "rerun": rerun,
        })
        return {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
            "notes": [],
        }
    return fake


def test_main_passes_repeated_rerun_values(tmp_path, monkeypatch):
    repo_root, _ = build(tmp_path)
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_check_readiness(received))

    code = provenance_tracker.main([
        "verify", "--rerun=P-FOO", "--rerun", "P-BAR", "--model=m",
        "--repo-root=" + str(repo_root),
    ])

    assert code == 0
    assert len(received) == 1
    assert list(received[0]["rerun"]) == ["P-FOO", "P-BAR"]


def test_main_rerun_usage_errors(tmp_path, monkeypatch, capsys):
    repo_root, _ = build(tmp_path)
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_check_readiness(received))

    capsys.readouterr()
    code = provenance_tracker.main([
        "verify", "--rerun=P-FOO", "--repo-root=" + str(repo_root),
    ])
    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines()[0] == "usage error: --rerun needs --model"

    code = provenance_tracker.main([
        "verify", "--rerun=P-NOPE", "--model=m", "--repo-root=" + str(repo_root),
    ])
    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines()[0] == "usage error: no component realizes P-NOPE"

    assert received == []