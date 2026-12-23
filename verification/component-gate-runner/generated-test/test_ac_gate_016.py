# hotdocs-criterion: sha256:34ccdd330ecb0da8b5b02578413560dd34f25a5cb02aff08dbb6d315ef7054d0
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_PRELUDE = (
    "def _log(name, *args, **kwargs):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(name + ' ' + repr(args) + ' ' + repr(sorted(kwargs)) + '\\n')\n"
)


def _write(repo_root, slug, source, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = "LOG = " + repr(str(log_path)) + "\n" + LOG_PRELUDE + source
    (d / (module + ".py")).write_text(text)


def _build_repo(repo_root, failure_detail):
    log_path = repo_root / "calls.log"

    comp_dir = repo_root / "specs" / "components" / "foo"
    (comp_dir / "requirements").mkdir(parents=True, exist_ok=True)
    (comp_dir / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    (comp_dir / "requirements" / "R-FOO-002.md").write_text(
        "# R-FOO-002\n\n**R-FOO-002** — foo MUST work.\n"
    )
    (comp_dir / "acceptance" / "AC-FOO-002.md").write_text(
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n\n"
        "```gherkin\nGiven x\nWhen y\nThen z\n```\n"
    )

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@5.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "generator": "generator@3.0.0+v11",
    }
    parts = {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}
    bundle_hash = "sha256:" + "3" * 64

    miss = {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }

    _write(repo_root, "provenance-checker", (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(bundle_hash) + "\n"
        "        self.spec_bundle_parts = " + repr(parts) + "\n"
        "        self.gate_versions = " + repr(gate_versions) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id)\n"
        "    return dict(" + repr(miss) + ")\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    _write(repo_root, "spec-reviewer", (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check', targets)\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    spec_bundle = {
        "component_id": "comp-foo",
        "spec_bundle_hash": bundle_hash,
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": parts,
    }
    _write(repo_root, "spec-bundle-assembler", (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id, mode)\n"
        "    return dict(" + repr(spec_bundle) + ")\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-002',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    ), log_path)

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "implementation",
                "failure_detail": failure_detail,
            }
        ],
        "requirement_results": {"R-FOO-002": "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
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
        "files": {"foo.py": "X = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": [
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
        ],
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": {"ok": True, "findings": []},
    }
    _write(repo_root, "generation-loop", (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, model)\n"
        "    return " + repr(loop_result) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    return (lambda bundle: {'model_call_error': None, 'file': None},\n"
        "            lambda bundle: {'result': 'pass', 'rationale': ''})\n"
    ), log_path)

    _write(repo_root, "provenance-tracker", (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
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
        "    return 0\n"
    ), log_path)

    _write(repo_root, "verifier-orchestrator", (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(verification_report) + "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    license_result = {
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
    _write(repo_root, "license-scanner", (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(license_result) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    secret_result = {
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
    _write(repo_root, "secret-scanner", (
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(secret_result) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(dict(secret_result, scope="precommit")) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    _write(repo_root, "provenance-writer", (
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ), log_path)

    return log_path


def _run(repo_root, capsys):
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    return code, out


def test_failing_comparison_shows_expected_and_actual(tmp_path, capsys):
    detail = {"message": "kind differs", "expected": "value_conflict", "actual": "x" * 400}
    log_path = _build_repo(tmp_path, detail)

    code, out = _run(tmp_path, capsys)

    assert log_path.is_file()
    assert "run_attempts" in log_path.read_text()
    assert code == 1
    assert "AC-FOO-002: kind differs" in out
    lines = out.splitlines()
    assert "  expected: 'value_conflict'" in lines
    expected_actual = "  actual: " + repr("x" * 400)[:300]
    assert expected_actual in lines


def test_message_only_detail_prints_no_expected_or_actual(tmp_path, capsys):
    detail = {"message": "kind differs"}
    log_path = _build_repo(tmp_path, detail)

    code, out = _run(tmp_path, capsys)

    assert log_path.is_file()
    assert "run_attempts" in log_path.read_text()
    assert code == 1
    assert "AC-FOO-002: kind differs" in out
    for line in out.splitlines():
        assert not line.startswith("  expected:")
        assert not line.startswith("  actual:")