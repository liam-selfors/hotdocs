# hotdocs-criterion: sha256:e8d6897ea885605b109adbc0df55f62b5ce60c066f131a2092c45b630dc72ac4
"""AC-TRACK-022: check_readiness's `rerun` and main's `--rerun` (R-TRACK-020)."""

import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(slug, capability):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + capability + "]\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def _provenance_checker_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "class Key:\n"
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
        "    return Key()\n"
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


def _capability_verifier_source(log_path, run_result):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RUN_RESULT = " + repr(run_result) + "\n"
        "GATE_VERSION = 'capability_scenario_verifier@5.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _report(capability_id, result):\n"
        "    return {capability_id: {'overall': result, 'scenarios': [\n"
        "        {'id': 'CS-1', 'kind': 'compiled', 'result': result}]}}\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log({'fn': 'check_capability_provenance', 'capability_id': capability_id,\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {'hit': True, 'reason': None,\n"
        "            'capability_scenario_report': _report(capability_id, 'pass'),\n"
        "            'environment_changes': []}\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log({'fn': 'run_capability_gates', 'capability_id': capability_id,\n"
        "          'repo_root': str(repo_root), 'model': model, 'seed': seed,\n"
        "          'llm_backend_is_none': llm_backend is None, 'rerun': rerun})\n"
        "    return {'hit': False, 'reason': None,\n"
        "            'capability_scenario_report': _report(capability_id, RUN_RESULT),\n"
        "            'environment_changes': []}\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    _log({'fn': 'rerun_capability_scenarios', 'capability_id': capability_id})\n"
        "    return _report(capability_id, 'pass')\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'run_capability_scenarios'})\n"
        "    return {}\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _s(scope):\n"
        "    return {\n"
        "        'scope': scope,\n"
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
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return _s('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return _s('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )


def _impact_analyzer_source(log_path, ids):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "IDS = " + repr(list(ids)) + "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(list(changed_ids)) + '\\n')\n"
        "    return {'impacted': [{'component_id': cid, 'reason': 'direct', 'via': None}\n"
        "                         for cid in IDS],\n"
        "            'precondition_error': None}\n"
    )


def _build(tmp_path, run_result="pass", impact_ids=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True)
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md("foo", "P-FOO"))
    _write(repo_root / "specs" / "components" / "bar" / "component.md", _component_md("bar", "P-BAR"))
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(logs / "checker.log"),
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        _capability_verifier_source(logs / "capability.log", run_result),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(logs / "secret.log"),
    )
    if impact_ids is not None:
        _write(
            repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
            _impact_analyzer_source(logs / "impact.log", impact_ids),
        )
    return repo_root, logs


def _capability_calls(logs):
    path = logs / "capability.log"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _same_path(a, b):
    return Path(a).resolve() == Path(b).resolve()


def test_rerun_named_capability_runs_gates_with_rerun(tmp_path):
    repo_root, logs = _build(tmp_path)
    result = provenance_tracker.check_readiness(repo_root, model="m", seed=3, rerun=["P-FOO"])
    assert field(result, "ready") is True

    calls = _capability_calls(logs)
    runs = [c for c in calls if c["fn"] == "run_capability_gates"]
    checks = [c for c in calls if c["fn"] == "check_capability_provenance"]
    assert len(runs) == 1
    run = runs[0]
    assert run["capability_id"] == "P-FOO"
    assert _same_path(run["repo_root"], repo_root)
    assert run["model"] == "m"
    assert run["seed"] == 3
    assert run["llm_backend_is_none"] is True
    assert run["rerun"] is True
    assert [c["capability_id"] for c in checks] == ["P-BAR"]


def test_rerun_capability_outside_blast_radius_is_still_run(tmp_path):
    repo_root, logs = _build(tmp_path, impact_ids=["comp-foo"])
    provenance_tracker.check_readiness(repo_root, ["comp-foo"], model="m", rerun=["P-BAR"])

    calls = _capability_calls(logs)
    runs = [c for c in calls if c["fn"] == "run_capability_gates"]
    checks = [c for c in calls if c["fn"] == "check_capability_provenance"]
    assert [c["capability_id"] for c in runs] == ["P-BAR"]
    assert runs[0]["rerun"] is True
    assert [c["capability_id"] for c in checks] == ["P-FOO"]


def test_rerun_failure_is_reported(tmp_path):
    repo_root, logs = _build(tmp_path, run_result="fail")
    result = provenance_tracker.check_readiness(repo_root, model="m", rerun=["P-FOO"])
    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == ["P-FOO: capability scenarios failed: CS-1"]


def _recording_fake(received):
    def fake_check_readiness(*args, **kwargs):
        received.append({"args": args, "kwargs": kwargs})
        return {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
            "notes": [],
        }

    return fake_check_readiness


def test_main_passes_repeated_rerun_values(tmp_path, monkeypatch, capsys):
    repo_root, logs = _build(tmp_path)
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_fake(received))
    code = provenance_tracker.main(
        ["verify", "--rerun=P-FOO", "--rerun", "P-BAR", "--model=m", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()
    assert code == 0
    assert len(received) == 1
    assert list(received[0]["kwargs"]["rerun"]) == ["P-FOO", "P-BAR"]


def test_main_rerun_usage_errors(tmp_path, monkeypatch, capsys):
    repo_root, logs = _build(tmp_path)
    received = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _recording_fake(received))

    code = provenance_tracker.main(["verify", "--rerun=P-FOO", "--repo-root=" + str(repo_root)])
    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines()[0] == "usage error: --rerun needs --model"

    code = provenance_tracker.main(
        ["verify", "--rerun=P-NOPE", "--model=m", "--repo-root=" + str(repo_root)]
    )
    err = capsys.readouterr().err
    assert code == 2
    assert err.splitlines()[0] == "usage error: no component realizes P-NOPE"

    assert received == []