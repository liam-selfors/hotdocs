# hotdocs-criterion: sha256:b343bfae08fb69e6ae73f403a460d6dd90b2428b6dc46af46174ab4191cf445c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_line(log_path, name):
    return (
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as _f:\n"
        "        _f.write(" + repr(name) + " + '\\n')\n"
    )


def _build_repo(repo_root, failure_detail):
    log_path = repo_root / "calls.log"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n\n"
        "## Purpose\n\n"
        "A fixture component.\n",
    )

    spec_bundle_parts = {"spec": "sha256:" + "a" * 64, "dependency_code": "sha256:" + "b" * 64}
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@5.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "generator": "generator@3.0.0+v11",
    }
    bundle_hash = "sha256:" + "c" * 64

    # provenance-checker
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(bundle_hash) + "\n"
        "        self.spec_bundle_parts = " + repr(spec_bundle_parts) + "\n"
        "        self.gate_versions = " + repr(gate_versions) + "\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,"
        " 'adapter_sha256': 'sha256:' + 'd' * 64, 'versions': {'python': '3.12.4'},"
        " 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        + _log_line(log_path, "current_sealed_key")
        + "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        + _log_line(log_path, "current_provenance_key")
        + "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + _log_line(log_path, "check_provenance")
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        + _log_line(log_path, "check_sealed_provenance")
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',"
        " 'verification_report': None, 'license_scan': None, 'secret_scan': None,"
        " 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    # spec-reviewer
    _write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        "def open_contradictions(component_id, repo_root):\n"
        + _log_line(log_path, "open_contradictions")
        + "    return []\n",
    )

    # spec-bundle-assembler
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        + _log_line(log_path, "assemble")
        + "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(bundle_hash) + ","
        " 'spec': 'spec', 'interface': 'interface', 'constraints': '',"
        " 'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},"
        " 'vars': {}, 'glossary': '', 'hint_code': None,"
        " 'spec_bundle_parts': " + repr(spec_bundle_parts) + "}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + _log_line(log_path, "assemble_criterion")
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',"
        " 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',"
        " 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    criterion = {
        "id": "AC-FOO-002",
        "covers": "R-FOO-002",
        "kind": "generated-test",
        "result": "fail",
        "failure_origin": "implementation",
        "failure_detail": failure_detail,
    }
    report = {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-002": "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.95,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 20,
        "mutation_killed": 19,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": bundle_hash,
        "model": "m",
        "prompt_version": "v11",
        "cache_hit": False,
        "files": {"foo.py": "def run():\n    return 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    attempts = [
        {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "fail",
            "failed_requirements": ["R-FOO-002"],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ]
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": attempts,
        "generation_result": generation_result,
        "verification_report": report,
        "surface_report": {"ok": True, "findings": []},
    }

    # generation-loop
    _write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',"
        " 'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        + _log_line(log_path, "run_attempts")
        + "    return " + repr(loop_result) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + _log_line(log_path, "make_closures")
        + "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    # provenance-tracker
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + _log_line(log_path, "write_attempt_record")
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,"
        " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        " 'generation': {}, 'verification': None}\n",
    )

    # verifier-orchestrator
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + _log_line(log_path, "verify")
        + "    return " + repr(report) + "\n",
    )

    # license-scanner
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        + _log_line(log_path, "license_scan")
        + "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',"
        " 'evaluated': True, 'reason': None, 'similarity_score': 0.1, 'block_threshold': 0.7,"
        " 'blocked': False, 'matches': [], 'notified': False,"
        " 'notification_delivery_error': None, 'cache_hit': False}\n",
    )

    # secret-scanner
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def scan(repo_root):\n"
        + _log_line(log_path, "secret_scan")
        + "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',"
        " 'flagged': False, 'matches': [], 'allowed': [], 'digests': [],"
        " 'unused_allowlist_entries': [], 'notified': False,"
        " 'notification_delivery_error': None, 'cache_hit': False}\n",
    )

    # provenance-writer
    _write(
        repo_root / "gen" / "provenance-writer" / "provenance_writer.py",
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        + _log_line(log_path, "write_provenance")
        + "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + _log_line(log_path, "write_sealed_provenance")
        + "    return None\n",
    )

    return log_path


def _run(repo_root, capsys):
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_failing_comparison_is_shown_with_expected_and_actual_cut_to_300(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    actual_value = "x" * 400
    log_path = _build_repo(
        repo_root,
        {"message": "kind differs", "expected": "value_conflict", "actual": actual_value},
    )

    code, out, err = _run(repo_root, capsys)

    assert log_path.is_file()
    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "run_attempts" in calls

    assert code == 1, (out, err)
    text = out
    assert "AC-FOO-002: kind differs" in text, text
    lines = text.splitlines()
    assert "  expected: 'value_conflict'" in lines, text
    expected_actual = "  actual: " + repr(actual_value)[:300]
    assert expected_actual in lines, text
    actual_lines = [line for line in lines if line.startswith("  actual: ")]
    assert actual_lines == [expected_actual], actual_lines


def test_failure_detail_with_only_message_prints_no_expected_or_actual(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = _build_repo(repo_root, {"message": "kind differs"})

    code, out, err = _run(repo_root, capsys)

    assert log_path.is_file()
    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "run_attempts" in calls

    assert code == 1, (out, err)
    assert "AC-FOO-002: kind differs" in out, out
    for line in (out + "\n" + err).splitlines():
        assert not line.startswith("  expected:"), line
        assert not line.startswith("  actual:"), line