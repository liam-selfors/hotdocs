# hotdocs-criterion: sha256:6024bb38c126e8b20cc401a1a80bba1a9122557aa04f94ca24f096ffff888078
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


H = "sha256:" + "0" * 64

LICENSE_RESULT = {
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

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

STORED_LICENSE = dict(LICENSE_RESULT, gate_version="license_scanner@4.0.0-stored")
STORED_SECRET = dict(SECRET_RESULT, gate_version="secret_scanner@stored")

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0",
    "generator": "generator@3.0.0+v11",
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": H,
    "model": "m-test",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": {"category": "network", "message": "unreachable"},
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": False,
    "stop_reason": "not_retried",
    "attempts": [
        {
            "number": 1,
            "outcome": "generation_failed",
            "retry_feedback": [],
            "error_category": "network",
            "surface_ok": None,
            "overall": None,
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": None,
    "surface_report": None,
}

PRELUDE = (
    "import json\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'kw': kw}, default=str) + '\\n')\n"
)

CHECKER_BODY = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = H\n"
    "        self.spec_bundle_parts = {'spec': H, 'dependency_code': H}\n"
    "        self.gate_versions = dict(GATE_VERSIONS)\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': H, 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}]\n"
    "        self.drivers = []\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('provenance_checker.current_sealed_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return None\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('provenance_checker.current_provenance_key', component_id=component_id, repo_root=str(repo_root))\n"
    "    return _Key()\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('provenance_checker.check_provenance', component_id=component_id, repo_root=str(repo_root))\n"
    "    if HIT:\n"
    "        return {'hit': True, 'reason': None, 'verification_report': VERIFICATION_REPORT,\n"
    "                'license_scan': STORED_LICENSE, 'secret_scan': STORED_SECRET,\n"
    "                'environment_changes': [], 'environment_error': None,\n"
    "                'code_changes': [], 'notes': []}\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': [], 'notes': []}\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('provenance_checker.check_sealed_provenance', component_id=component_id, repo_root=str(repo_root))\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
    "            'source_hash': None, 'written_at': None}\n"
)

REVIEWER_BODY = (
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_reviewer.check')\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    return lambda term, local_text, glossary_text: None\n"
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('spec_reviewer.open_contradictions', component_id=component_id, repo_root=str(repo_root))\n"
    "    return []\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('spec_bundle_assembler.assemble', component_id=component_id, repo_root=str(repo_root), mode=mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': H, 'spec': 's', 'interface': 'i',\n"
    "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
    "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': H, 'dependency_code': H}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
)

LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('generation_loop.run_attempts', component_id=component_id, repo_root=str(repo_root))\n"
    "    return LOOP_RESULT\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('generation_loop.make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('provenance_tracker.write_attempt_record', component_id=component_id)\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verifier_orchestrator.verify', component_id=component_id, repo_root=str(repo_root))\n"
    "    return VERIFICATION_REPORT\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scanner.scan', component_id=component_id, repo_root=str(repo_root))\n"
    "    return RESULT\n"
    "def gate_version(repo_root):\n"
    "    return RESULT['gate_version']\n"
)

SECRET_BODY = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "def scan(repo_root):\n"
    "    _log('secret_scanner.scan', repo_root=str(repo_root))\n"
    "    return RESULT\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scanner.scan_files')\n"
    "    return RESULT\n"
    "def gate_version(repo_root):\n"
    "    return RESULT['gate_version']\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_BODY = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_provenance', component_id=component_id)\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('provenance_writer.write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


def _constants(log, hit):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + "HIT = " + repr(hit) + "\n"
        + "H = " + repr(H) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        + "STORED_LICENSE = " + repr(STORED_LICENSE) + "\n"
        + "STORED_SECRET = " + repr(STORED_SECRET) + "\n"
        + "LOOP_RESULT = " + repr(LOOP_RESULT) + "\n"
    )


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _build(repo_root, hit):
    log = repo_root / "calls.log"
    log.write_text("")
    head = _constants(log, hit) + PRELUDE
    _write(repo_root, "provenance-checker", "provenance_checker", head + CHECKER_BODY)
    _write(repo_root, "spec-reviewer", "spec_reviewer", head + REVIEWER_BODY)
    _write(repo_root, "spec-bundle-assembler", "spec_bundle_assembler", head + ASSEMBLER_BODY)
    _write(repo_root, "generation-loop", "generation_loop", head + LOOP_BODY)
    _write(repo_root, "provenance-tracker", "provenance_tracker", head + TRACKER_BODY)
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", head + VERIFIER_BODY)
    _write(
        repo_root, "license-scanner", "license_scanner",
        head + "RESULT = " + repr(LICENSE_RESULT) + "\n" + LICENSE_BODY,
    )
    _write(
        repo_root, "secret-scanner", "secret_scanner",
        head + "RESULT = " + repr(SECRET_RESULT) + "\n" + SECRET_BODY,
    )
    _write(repo_root, "provenance-writer", "provenance_writer", head + WRITER_BODY)

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True)
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST work.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n"
    )
    return log


def _calls(log):
    return [json.loads(line) for line in Path(log).read_text().splitlines() if line.strip()]


def test_miss_with_generation_failed_runs_both_scanners(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build(repo_root, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = _calls(log)
    names = [c["fn"] for c in calls]
    assert "generation_loop.run_attempts" in names, names

    lic = [c for c in calls if c["fn"] == "license_scanner.scan"]
    assert len(lic) == 1, names
    assert lic[0]["kw"]["component_id"] == "comp-foo"
    assert lic[0]["kw"]["repo_root"] == str(repo_root)

    sec = [c for c in calls if c["fn"] == "secret_scanner.scan"]
    assert len(sec) == 1, names
    assert sec[0]["kw"]["repo_root"] == str(repo_root)

    assert field(result, "license_scan") == LICENSE_RESULT
    assert field(result, "secret_scan") == SECRET_RESULT


def test_short_circuiting_hit_calls_neither_scanner(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _build(repo_root, hit=True)

    component_gate_runner.run_component_gates("comp-foo", repo_root, "m-test")

    calls = _calls(log)
    names = [c["fn"] for c in calls]
    assert "provenance_checker.check_provenance" in names, names
    assert "license_scanner.scan" not in names, names
    assert "secret_scanner.scan" not in names, names