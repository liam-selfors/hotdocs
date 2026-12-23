# hotdocs-criterion: sha256:4fb7ab8edc98d0170260afc51c83ec8f09bbe3bf582e1601bebca0102b6efb34
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG_HELPER = (
    "import json as _json\n"
    "def _log(name, **kw):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(_json.dumps({'call': name, 'args': {k: repr(v) for k, v in kw.items()}}) + '\\n')\n"
)


def _module(log_path, body):
    return "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER + body


LICENSE_RESULT = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
    "evaluated": True,
    "reason": None,
    "similarity_score": 0.1,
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
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:aa", "dependency_code": "sha256:bb"}


def _report(failure_detail):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "implementation",
                "failure_detail": failure_detail,
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _build_repo(repo_root, log_path, failure_detail):
    gen = repo_root / "gen"

    # component spec the CLI requires
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — foo MUST differ.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\nIt works.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n\nIt differs.\n",
    )

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        _module(
            log_path,
            "class _Key:\n"
            "    def __init__(self):\n"
            "        self.spec_bundle_hash = 'sha256:abc'\n"
            "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
            "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
            "        self.assets = []\n"
            "        self.drivers = []\n"
            "def current_sealed_key(component_id, repo_root):\n"
            "    _log('current_sealed_key', component_id=component_id)\n"
            "    return None\n"
            "def current_provenance_key(component_id, repo_root):\n"
            "    _log('current_provenance_key', component_id=component_id)\n"
            "    return _Key()\n"
            "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
            "    _log('check_provenance', component_id=component_id)\n"
            "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
            "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
            "            'environment_error': None, 'code_changes': []}\n"
            "def check_sealed_provenance(component_id, repo_root):\n"
            "    _log('check_sealed_provenance', component_id=component_id)\n"
            "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
            "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
            "            'written_at': None}\n",
        ),
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        _module(
            log_path,
            "def open_contradictions(component_id, repo_root):\n"
            "    _log('open_contradictions', component_id=component_id)\n"
            "    return []\n"
            "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
            "    _log('check')\n"
            "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
            "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
            "def glossary_judge(model, llm_backend=None):\n"
            "    def judge(term, local_text, glossary_text):\n"
            "        return None\n"
            "    return judge\n"
            "def main(argv=None):\n"
            "    return 0\n",
        ),
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _module(
            log_path,
            "class PreconditionFailure(Exception):\n"
            "    pass\n"
            "def assemble(component_id, repo_root, mode='cold'):\n"
            "    _log('assemble', component_id=component_id, mode=mode)\n"
            "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
            "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
            "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
            "            'hint_code': None, 'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
            "def assemble_criterion(component_id, criterion_id, repo_root):\n"
            "    _log('assemble_criterion', component_id=component_id)\n"
            "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
            "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
            "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
        ),
    )

    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:abc",
        "model": "m",
        "prompt_version": "v12",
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
    attempt = {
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
    _write(
        gen / "generation-loop" / "generation_loop.py",
        _module(
            log_path,
            "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
            "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
            "                      'missing_asset', 'malformed_layout')\n"
            "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
            "                 retry_feedback=None, seed=0, llm_backend=None,\n"
            "                 allow_unisolated_exec=False, on_attempt=None):\n"
            "    _log('run_attempts', component_id=component_id, model=model)\n"
            "    return {'passed': False, 'stop_reason': 'max_attempts',\n"
            "            'attempts': [" + repr(attempt) + "],\n"
            "            'generation_result': " + repr(generation_result) + ",\n"
            "            'verification_report': " + repr(_report(failure_detail)) + ",\n"
            "            'surface_report': {'ok': True, 'findings': []}}\n"
            "def make_closures(model, seed, repo_root, llm_backend=None):\n"
            "    _log('make_closures', model=model)\n"
            "    def test_author(bundle):\n"
            "        return {'model_call_error': None, 'file': None}\n"
            "    def judge(bundle):\n"
            "        return {'result': 'pass', 'rationale': None}\n"
            "    return (test_author, judge)\n",
        ),
    )

    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        _module(
            log_path,
            "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
            "    _log('write_attempt_record', component_id=component_id)\n"
            "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
            "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
            "            'generation': {}, 'verification': None}\n"
            "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
            "                    rerun_on_env_drift=False, rerun=None):\n"
            "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
            "            'secret_scan': None, 'not_ready_reasons': []}\n"
            "def last_requirement_failures(component_id, repo_root):\n"
            "    return []\n"
            "def main(argv=None):\n"
            "    return 0\n",
        ),
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        _module(
            log_path,
            "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
            "DEFAULT_TEST_TIMEOUT = 300.0\n"
            "def verify(component_id, repo_root, judge=None, test_author=None):\n"
            "    _log('verify', component_id=component_id)\n"
            "    return " + repr(_report(failure_detail)) + "\n",
        ),
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        _module(
            log_path,
            "def scan(component_id, repo_root):\n"
            "    _log('license_scan', component_id=component_id)\n"
            "    return " + repr(LICENSE_RESULT) + "\n"
            "def gate_version(repo_root):\n"
            "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n",
        ),
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        _module(
            log_path,
            "def scan(repo_root):\n"
            "    _log('secret_scan')\n"
            "    return " + repr(SECRET_RESULT) + "\n"
            "def scan_files(paths, repo_root=None):\n"
            "    return " + repr(dict(SECRET_RESULT, scope="precommit")) + "\n"
            "def gate_version(repo_root):\n"
            "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
            "def propose(repo_root):\n"
            "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
        ),
    )

    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        _module(
            log_path,
            "def write_provenance(component_id, inputs, repo_root):\n"
            "    _log('write_provenance', component_id=component_id)\n"
            "    return None\n"
            "def write_sealed_provenance(component_id, inputs, repo_root):\n"
            "    _log('write_sealed_provenance', component_id=component_id)\n"
            "    return None\n"
            "def code_files(component_id, repo_root):\n"
            "    return {}\n",
        ),
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run(tmp_path, capsys, failure_detail):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, failure_detail)
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    return rc, captured.out, _calls(log_path)


def test_failing_comparison_is_shown_with_expected_and_truncated_actual(tmp_path, capsys):
    detail = {"message": "kind differs", "expected": "value_conflict", "actual": "x" * 400}
    rc, out, calls = _run(tmp_path, capsys, detail)

    assert "run_attempts" in calls
    assert rc == 1
    assert "AC-FOO-002: kind differs" in out
    lines = out.splitlines()
    assert "  expected: 'value_conflict'" in lines
    expected_actual = "  actual: " + repr("x" * 400)[:300]
    assert expected_actual in lines, out


def test_no_expected_or_actual_lines_when_detail_has_only_message(tmp_path, capsys):
    detail = {"message": "kind differs"}
    rc, out, calls = _run(tmp_path, capsys, detail)

    assert "run_attempts" in calls
    assert rc == 1
    for line in out.splitlines():
        assert not line.startswith("  expected:"), out
        assert not line.startswith("  actual:"), out