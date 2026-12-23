# hotdocs-criterion: sha256:2bc8b67c27a2355161216af9e0665f07a327c6fe2a3b3b42a00c7293cc1f39a5
import importlib.util
import sys
from pathlib import Path

import component_gate_runner


F = "run(a) is documented, but gen/foo/foo.py defines run(a, repo_root)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _report(with_drift):
    report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": bool(with_drift),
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
        report["interface_drift_findings"] = [F]
    return report


def _generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


LICENSE = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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

SECRET = {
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


def _log_line(log):
    return (
        "def _log(name, *args, **kwargs):\n"
        "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + ' ' + repr(args) + ' ' + repr(sorted(kwargs)) + '\\n')\n\n"
    )


def _build_repo(repo_root, with_drift):
    log = repo_root / "calls.log"
    gen = repo_root / "gen"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\n"
        "sealed: true\nsource_path: legacy/foo/\ndepends_on: []\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST run.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        "import types\n\n" + _log_line(log)
        + "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:1', 'dependency_code': 'sha256:2'},\n"
        "        gate_versions={'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                       'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'},\n"
        "        assets=[], drivers=[])\n\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        _log_line(log)
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _log_line(log)
        + "class PreconditionFailure(Exception):\n    pass\n\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    attempt = {
        "number": 1, "outcome": "verification_failed", "retry_feedback": [],
        "error_category": None, "surface_ok": True, "overall": "fail",
        "failed_requirements": [], "transcript_sha256": None, "reauthored_tests": [],
    }
    _write(
        gen / "generation-loop" / "generation_loop.py",
        _log_line(log)
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id)\n"
        "    return {'passed': False, 'stop_reason': 'max_attempts',\n"
        "            'attempts': [" + repr(attempt) + "],\n"
        "            'generation_result': " + repr(_generation_result()) + ",\n"
        "            'verification_report': " + repr(_report(with_drift)) + ",\n"
        "            'surface_report': None}\n\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        _log_line(log)
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        _log_line(log)
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(_report(with_drift)) + "\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        _log_line(log)
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(LICENSE) + "\n\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        _log_line(log)
        + "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET) + "\n\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET) + "\n\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        _log_line(log)
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )
    return log


def _run(repo_root, capsys):
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    return code, out


def test_interface_drift_finding_printed_once(tmp_path, capsys):
    log = _build_repo(tmp_path, with_drift=True)
    code, out = _run(tmp_path, capsys)
    assert log.is_file() and "run_attempts" in log.read_text(encoding="utf-8")
    assert code == 1
    lines = out.splitlines()
    assert lines.count("interface drift: " + F) == 1


def test_no_interface_drift_line_when_field_absent(tmp_path, capsys):
    log = _build_repo(tmp_path, with_drift=False)
    code, out = _run(tmp_path, capsys)
    assert log.is_file() and "run_attempts" in log.read_text(encoding="utf-8")
    assert code == 1
    for line in out.splitlines():
        assert not line.startswith("interface drift:")