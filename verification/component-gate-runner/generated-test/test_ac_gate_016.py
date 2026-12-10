# hotdocs-criterion: sha256:c3dd4f885e0caf45e5a63340fab7a0ae8b4e7e42b611c524b8be942839542d1f
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, *args, **kwargs):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps([name, [repr(a) for a in args], sorted(kwargs)]) + '\\n')\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}
SPEC_HASH = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

LICENSE = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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


def _report(failure_detail):
    return {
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


def _build_repo(repo_root, failure_detail):
    log = repo_root / "calls.log"
    h = _header(log)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n"
    )

    _write(repo_root, "provenance-checker", h +
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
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
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n"
    )

    _write(repo_root, "spec-reviewer", h +
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id)\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    return lambda term, local_text, glossary_text: None\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )

    bundle = {
        "component_id": "comp-foo", "spec_bundle_hash": SPEC_HASH, "spec": "", "interface": "",
        "constraints": "", "dependency_interfaces": {}, "dependency_context": {},
        "dependency_usage": {}, "vars": {}, "glossary": "", "hint_code": None,
        "spec_bundle_parts": PARTS,
    }
    _write(repo_root, "spec-bundle-assembler", h +
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id)\n"
        "    return " + repr(bundle) + "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id, criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    )

    generation_result = {
        "component_id": "comp-foo", "spec_bundle_hash": SPEC_HASH, "model": "m",
        "prompt_version": "v11", "cache_hit": False, "files": {"foo.py": "X = 1\n"},
        "model_call_error": None, "refused": None, "retry_feedback": None, "mode": "single",
        "transcript_sha256": None, "turns": 1, "tool_calls": 0, "isolation": None,
    }
    attempts = [{
        "number": 1, "outcome": "verification_failed", "retry_feedback": [],
        "error_category": None, "surface_ok": True, "overall": "fail",
        "failed_requirements": ["R-FOO-002"], "transcript_sha256": None,
        "reauthored_tests": [],
    }]
    loop_result = {
        "passed": False, "stop_reason": "repeated_failure", "attempts": attempts,
        "generation_result": generation_result,
        "verification_report": _report(failure_detail),
        "surface_report": {"ok": True, "findings": []},
    }
    _write(repo_root, "generation-loop", h +
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset',\n"
        "    'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id, model)\n"
        "    return " + repr(loop_result) + "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', model)\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )

    _write(repo_root, "provenance-tracker", h +
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id)\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )

    _write(repo_root, "verifier-orchestrator", h +
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id)\n"
        "    return " + repr(_report(failure_detail)) + "\n"
    )

    _write(repo_root, "license-scanner", h +
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id)\n"
        "    return " + repr(LICENSE) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n"
    )

    _write(repo_root, "secret-scanner", h +
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    r = " + repr(SECRET) + "\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )

    _write(repo_root, "provenance-writer", h +
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id)\n"
        "    return None\n"
    )
    return log


def _logged_names(log):
    if not log.is_file():
        return []
    return [json.loads(line)[0] for line in log.read_text().splitlines() if line.strip()]


def _run(tmp_path, capsys, failure_detail):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build_repo(repo_root, failure_detail)
    capsys.readouterr()
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr()
    return code, out.out + "\n" + out.err, log


def test_failing_comparison_shows_expected_and_truncated_actual(tmp_path, capsys):
    detail = {"message": "kind differs", "expected": "value_conflict", "actual": "x" * 400}
    code, text, log = _run(tmp_path, capsys, detail)

    assert "run_attempts" in _logged_names(log)
    assert code == 1
    assert "AC-FOO-002: kind differs" in text
    lines = text.splitlines()
    assert "  expected: 'value_conflict'" in lines
    expected_actual = "  actual: " + repr("x" * 400)[:300]
    assert expected_actual in lines
    actual_lines = [ln for ln in lines if ln.startswith("  actual: ")]
    assert actual_lines == [expected_actual]


def test_message_only_failure_detail_has_no_expected_or_actual_lines(tmp_path, capsys):
    detail = {"message": "kind differs"}
    code, text, log = _run(tmp_path, capsys, detail)

    assert "run_attempts" in _logged_names(log)
    assert code == 1
    assert "AC-FOO-002: kind differs" in text
    for line in text.splitlines():
        assert not line.startswith("  expected:")
        assert not line.startswith("  actual:")