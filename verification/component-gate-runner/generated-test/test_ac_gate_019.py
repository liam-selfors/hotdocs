# hotdocs-criterion: sha256:6d458d798cf989ed19c1261ded4be74605299a92956a5de31e399871ee1094fa
import json
from pathlib import Path

import component_gate_runner


F = "run(a) is documented, but gen/foo/foo.py defines run(a, repo_root)"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _report(with_drift):
    report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 4,
        "mutation_killed": 4,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }
    if with_drift:
        report["interface_drift"] = True
        report["interface_drift_findings"] = [F]
    else:
        report["interface_drift"] = False
    return report


def _logger_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps([name, [repr(a) for a in args], "
        "{k: repr(v) for k, v in kwargs.items()}]) + '\\n')\n"
        "\n"
    )


LICENSE_RESULT = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
    "evaluated": True,
    "reason": None,
    "similarity_score": 0.0,
    "block_threshold": 0.7,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SECRET_RESULT = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0",
    "generator": "generator@3.0.0+v11",
}


def _setup(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    head = _logger_source(log_path)
    gen = repo_root / "gen"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        head
        + "from types import SimpleNamespace\n"
        + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', component_id, repo_root)\n"
        + "    return None\n"
        + "\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', component_id, repo_root)\n"
        + "    return SimpleNamespace(\n"
        + "        spec_bundle_hash=" + repr("sha256:abc") + ",\n"
        + "        spec_bundle_parts=" + repr({"spec": "sha256:a1", "dependency_code": "sha256:b2"}) + ",\n"
        + "        gate_versions=" + repr(GATE_VERSIONS) + ",\n"
        + "        assets=[],\n"
        + "        drivers=[],\n"
        + "    )\n"
        + "\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', component_id, repo_root)\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        + "            'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        head
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions', component_id, repo_root)\n"
        + "    return []\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble', component_id, repo_root, mode=mode)\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        + "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        + "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        + "            'hint_code': None,\n"
        + "            'spec_bundle_parts': {'spec': 'sha256:a1', 'dependency_code': 'sha256:b2'}}\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion', component_id, criterion_id, repo_root)\n"
        + "    raise PreconditionFailure('not used')\n",
    )

    attempts = [
        {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "fail",
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ]
    generation_result = {"files": {"foo.py": "x = 1\n"}, "model_call_error": None}

    _write(
        gen / "generation-loop" / "generation_loop.py",
        head
        + "REPORT = " + repr(report) + "\n"
        + "ATTEMPTS = " + repr(attempts) + "\n"
        + "GENERATION_RESULT = " + repr(generation_result) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        + "    'missing_asset', 'malformed_layout')\n"
        + "\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        + "                 allow_unisolated_exec=False, on_attempt=None):\n"
        + "    _log('run_attempts', component_id, repo_root, model, mode=mode,\n"
        + "         max_attempts=max_attempts, retry_feedback=retry_feedback, seed=seed)\n"
        + "    return {'passed': False, 'stop_reason': 'max_attempts', 'attempts': ATTEMPTS,\n"
        + "            'generation_result': GENERATION_RESULT, 'verification_report': REPORT,\n"
        + "            'surface_report': {'ok': True, 'findings': []}}\n"
        + "\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures', model, seed, repo_root)\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        head
        + "REPORT = " + repr(report) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify', component_id, repo_root)\n"
        + "    return REPORT\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record', component_id, spec_bundle_hash, repo_root)\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        + "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': {}, 'verification': None}\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        head
        + "RESULT = " + repr(LICENSE_RESULT) + "\n"
        + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan', component_id, repo_root)\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return RESULT['gate_version']\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        head
        + "RESULT = " + repr(SECRET_RESULT) + "\n"
        + "\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan', repo_root)\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return RESULT['gate_version']\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        head
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance', component_id, repo_root)\n"
        + "    return None\n"
        + "\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance', component_id, repo_root)\n"
        + "    return None\n",
    )

    return repo_root, log_path


def _called(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)[0] for line in log_path.read_text().splitlines() if line.strip()]


def _run(repo_root):
    return component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )


def test_interface_drift_finding_printed_once(tmp_path, capsys):
    repo_root, log_path = _setup(tmp_path, _report(with_drift=True))

    rc = _run(repo_root)
    out = capsys.readouterr().out

    assert "run_attempts" in _called(log_path)
    assert rc == 1
    lines = out.splitlines()
    assert lines.count("interface drift: " + F) == 1, out


def test_no_interface_drift_line_when_field_absent(tmp_path, capsys):
    repo_root, log_path = _setup(tmp_path, _report(with_drift=False))

    rc = _run(repo_root)
    out = capsys.readouterr().out

    assert "run_attempts" in _called(log_path)
    assert rc == 1
    for line in out.splitlines():
        assert not line.startswith("interface drift:"), out