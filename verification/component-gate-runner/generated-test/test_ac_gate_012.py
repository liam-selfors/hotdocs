# hotdocs-criterion: sha256:29c1ee4b8a5beaea7e7ccfb1901d8089111f45b35cba81d761d17ed08a4660df
import json
import os
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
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
    "overall": "pass",
}

LICENSE_SCAN = {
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

SECRET_SCAN = {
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

MISS = {
    "hit": False,
    "reason": "spec changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "environment_changes": [],
}

GENERATION_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v12",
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

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {"number": 1, "outcome": "passed", "retry_feedback": [],
         "error_category": None, "surface_ok": True, "overall": "pass",
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []}
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

MANIFEST = {
    "spec_bundle_hash": "sha256:abc",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "generation": {"mode": "agentic", "generator_version": "g@1",
                   "transcript_sha256": None, "turns": 4, "tool_calls": 7,
                   "isolation": "seatbelt"},
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "pipeline_version": "v1",
    "gate_versions": GATE_VERSIONS,
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-2",
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "assets": [],
    "drivers": [],
}


def _prelude(log_path, test_file):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "def _log(fn, **kw):\n"
        "    rec = dict(kw)\n"
        "    rec['fn'] = fn\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec) + '\\n')\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(repo_root, check_result, with_manifest=False):
    log_path = repo_root / "calls.log"
    test_file = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    pre = _prelude(log_path, test_file)
    gen = repo_root / "gen"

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
        "## Purpose\n\nFoo does foo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST foo.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen foo runs\nThen it foos\n```\n",
    )
    _write(test_file, "def test_foo():\n    assert True\n")

    if with_manifest:
        _write(gen / "foo" / ".provenance.json", json.dumps(MANIFEST))

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "CHECK = " + repr(check_result) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return CHECK\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )
    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "RESULT = " + repr(LOOP_RESULT) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', exists=os.path.exists(TEST_FILE))\n"
        "    return RESULT\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    _log('main')\n"
        "    return 0\n",
    )
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', exists=os.path.exists(TEST_FILE))\n"
        "    return REPORT\n",
    )
    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "RESULT = " + repr(LICENSE_SCAN) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n",
    )
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "RESULT = " + repr(SECRET_SCAN) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return RESULT\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )
    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
        "    return None\n",
    )
    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    _log('main')\n"
        "    return 0\n",
    )
    return log_path, test_file


def _read_log(log_path):
    if not os.path.exists(log_path):
        return []
    with open(log_path) as f:
        return [json.loads(line) for line in f if line.strip()]


def _calls(records, fn):
    return [r for r in records if r["fn"] == fn]


def test_miss_deletes_reauthored_test_before_run_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    log_path, test_file = _build_repo(repo_root, MISS)
    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])
    records = _read_log(log_path)
    runs = _calls(records, "run_attempts")
    assert len(runs) >= 1
    assert runs[0]["exists"] is False


def test_hit_with_reauthor_reverifies_after_deleting(tmp_path):
    repo_root = tmp_path / "repo"
    log_path, test_file = _build_repo(repo_root, HIT, with_manifest=True)
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(repo_root),
    ])
    records = _read_log(log_path)
    assert code == 0
    verifies = _calls(records, "verify")
    assert len(verifies) >= 1
    assert verifies[0]["exists"] is False
    assert _calls(records, "run_attempts") == []
    assert len(_calls(records, "write_provenance")) == 1


def test_hit_without_reauthor_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    log_path, test_file = _build_repo(repo_root, HIT, with_manifest=True)
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m",
        "--repo-root=" + str(repo_root),
    ])
    records = _read_log(log_path)
    assert code == 0
    assert test_file.exists()
    assert _calls(records, "verify") == []
    assert _calls(records, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log_path, test_file = _build_repo(repo_root, HIT, with_manifest=True)
    capsys.readouterr()
    code = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(repo_root),
    ])
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    first = lines[0]
    assert first.startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in first
    assert _read_log(log_path) == []