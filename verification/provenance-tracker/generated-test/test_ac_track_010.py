# hotdocs-criterion: sha256:d9566f437a2ab028e9f6cfa9370b240007903331c3ac61f47b0495480c6d5412
import importlib.util
import sys
from pathlib import Path

import pytest

import provenance_tracker


CAPABILITY = "P-FOO"
MODEL = "anthropic:claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


PASSING_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {"overall": "pass", "requirement_results": {}},
    "license_scan": {"blocked": False},
    "secret_scan": None,
    "environment_changes": [],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_component(repo_root):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [" + CAPABILITY + "]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component realizing " + CAPABILITY + ".\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", text)


def _write_provenance_checker(repo_root, log_dir):
    log = str(log_dir / "provenance_checker.log")
    src = (
        "class _Key:\n"
        "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
        "        self.spec_bundle_hash = spec_bundle_hash\n"
        "        self.spec_bundle_parts = spec_bundle_parts\n"
        "        self.gate_versions = gate_versions\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "\n"
        "LOG = " + repr(log) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _Key(\n"
        "        " + repr("sha256:" + "a" * 64) + ",\n"
        "        " + repr({"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}) + ",\n"
        "        " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + ",\n"
        "        [],\n"
        "        [],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return " + repr(PASSING_HIT) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return " + repr({
            "hit": False,
            "sealed": False,
            "reason": "not_sealed",
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "owners": None,
            "source_hash": None,
            "written_at": None,
        }) + "\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_secret_scanner(repo_root, log_dir):
    log = str(log_dir / "secret_scanner.log")
    src = (
        "LOG = " + repr(log) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def _write_capability_verifier(repo_root, log_dir, check_result, gates_result):
    check_log = str(log_dir / "check_capability_provenance.log")
    gates_log = str(log_dir / "run_capability_gates.log")
    src = (
        "GATE_VERSION = 'capability_scenario_verifier@5.0.0'\n"
        "\n"
        "class UnknownCapabilityError(ValueError):\n"
        "    pass\n"
        "\n"
        "class ModelRequiredError(ValueError):\n"
        "    pass\n"
        "\n"
        "CHECK_LOG = " + repr(check_log) + "\n"
        "GATES_LOG = " + repr(gates_log) + "\n"
        "CHECK_RESULT = " + repr(check_result) + "\n"
        "GATES_RESULT = " + repr(gates_result) + "\n"
        "\n"
        "def _log(path, line):\n"
        "    with open(path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def check_capability_provenance(capability_id, repo_root):\n"
        "    _log(CHECK_LOG, repr((capability_id, str(repo_root))))\n"
        "    return dict(CHECK_RESULT)\n"
        "\n"
        "def run_capability_gates(capability_id, repo_root, model=None, seed=0, llm_backend=None, *, rerun=False):\n"
        "    _log(GATES_LOG, repr((capability_id, str(repo_root), model, seed, llm_backend is None, rerun)))\n"
        "    return dict(GATES_RESULT)\n"
        "\n"
        "def run_capability_scenarios(blast_radius, repo_root, judge=None, test_author=None):\n"
        "    return {}\n"
        "\n"
        "def rerun_capability_scenarios(capability_id, repo_root):\n"
        "    return {}\n"
    )
    _write(
        repo_root / "gen" / "capability-scenario-verifier" / "capability_scenario_verifier.py",
        src,
    )


def _setup(tmp_path, check_result, gates_result):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    repo_root.mkdir()
    log_dir.mkdir()
    _write_component(repo_root)
    _write_provenance_checker(repo_root, log_dir)
    _write_secret_scanner(repo_root, log_dir)
    _write_capability_verifier(repo_root, log_dir, check_result, gates_result)
    return repo_root, log_dir


def _lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _miss(reason="no record"):
    return {
        "hit": False,
        "reason": reason,
        "capability_scenario_report": None,
        "environment_changes": [],
    }


def _fresh(report):
    return {
        "hit": False,
        "reason": "no record",
        "capability_scenario_report": report,
        "environment_changes": [],
    }


def test_passing_capability_run_makes_ready(tmp_path):
    report = {
        CAPABILITY: {
            "overall": "pass",
            "scenarios": [{"id": "CS-FOO-001", "kind": "compiled", "result": "pass"}],
        }
    }
    repo_root, log_dir = _setup(tmp_path, _miss(), _fresh(report))

    result = provenance_tracker.check_readiness(repo_root, model=MODEL, seed=7)

    assert field(result, "ready") is True
    assert list(field(result, "not_ready_reasons")) == []
    assert "comp-foo" in field(result, "components")
    assert CAPABILITY in field(result, "capabilities")

    check_calls = _lines(log_dir / "check_capability_provenance.log")
    assert len(check_calls) == 1
    gates_calls = _lines(log_dir / "run_capability_gates.log")
    assert len(gates_calls) == 1
    call = eval(gates_calls[0])
    assert call[0] == CAPABILITY
    assert call[2] == MODEL
    assert call[3] == 7
    assert call[4] is True


def test_failed_scenarios_reason_lists_failing_ids(tmp_path):
    report = {
        CAPABILITY: {
            "overall": "fail",
            "scenarios": [
                {"id": "CS-FOO-001", "kind": "compiled", "result": "pass"},
                {"id": "CS-FOO-002", "kind": "llm-judge", "result": "fail"},
                {"id": "CS-FOO-003", "kind": "llm-judge", "result": "skipped"},
                {"id": "CS-FOO-004", "kind": "generated-test", "result": "fail"},
            ],
        }
    }
    repo_root, log_dir = _setup(tmp_path, _miss(), _fresh(report))

    result = provenance_tracker.check_readiness(repo_root, model=MODEL)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "P-FOO: capability scenarios failed: CS-FOO-002, CS-FOO-004"
    ]
    assert len(_lines(log_dir / "run_capability_gates.log")) == 1


def test_empty_scenarios_from_run_reports_missing_scenarios(tmp_path):
    report = {CAPABILITY: {"overall": "fail", "scenarios": []}}
    repo_root, log_dir = _setup(tmp_path, _miss(), _fresh(report))

    result = provenance_tracker.check_readiness(repo_root, model=MODEL)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
    ]
    assert len(_lines(log_dir / "run_capability_gates.log")) == 1


def test_hit_with_empty_scenarios_short_circuits(tmp_path):
    report = {CAPABILITY: {"overall": "fail", "scenarios": []}}
    hit = {
        "hit": True,
        "reason": None,
        "capability_scenario_report": report,
        "environment_changes": [],
    }
    repo_root, log_dir = _setup(tmp_path, hit, _fresh(report))

    result = provenance_tracker.check_readiness(repo_root, model=MODEL)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "P-FOO: has no capability scenarios; add a CS- scenario to its file under specs/product/"
    ]
    assert len(_lines(log_dir / "check_capability_provenance.log")) == 1
    assert _lines(log_dir / "run_capability_gates.log") == []


def test_miss_without_model_needs_fresh_run(tmp_path):
    report = {
        CAPABILITY: {
            "overall": "pass",
            "scenarios": [{"id": "CS-FOO-001", "kind": "compiled", "result": "pass"}],
        }
    }
    repo_root, log_dir = _setup(tmp_path, _miss(), _fresh(report))

    result = provenance_tracker.check_readiness(repo_root, model=None)

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "P-FOO: needs a fresh run; pass --model"
    ]
    assert "comp-foo" in field(result, "components")
    assert _lines(log_dir / "run_capability_gates.log") == []