# hotdocs-criterion: sha256:c2a9578e67b81efc30e6e818ccacb11ead472febe606e8b20a53b19275c6f5d1
import json
import os
from pathlib import Path

import component_gate_runner


SLUG = "foo"
COMPONENT_ID = "comp-foo"
TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
    "gate_version": "license_scanner@4.0.0+abcdefabcdef",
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

MISS_RESULT = {
    "hit": False,
    "reason": "spec changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

HIT_RESULT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

GENERATION_RESULT = {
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

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {
            "number": 1,
            "outcome": "passed",
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "pass",
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ],
    "generation_result": GENERATION_RESULT,
    "verification_report": VERIFICATION_REPORT,
    "surface_report": {"ok": True, "findings": []},
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "spec": "spec",
    "interface": "interface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
}

COMMITTED_MANIFEST = {
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "generation": {
        "mode": "agentic",
        "generator_version": "g@1",
        "transcript_sha256": None,
        "turns": 4,
        "tool_calls": 7,
        "isolation": "seatbelt",
    },
}


def _prelude(log_path, test_file):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "def _log(fn, **extra):\n"
        "    rec = {'fn': fn}\n"
        "    rec.update(extra)\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(rec) + '\\n')\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _setup(tmp_path, check_result, with_manifest=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    test_file = repo_root / TEST_REL

    _write(
        repo_root / "specs" / "components" / SLUG / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Foo\n\n## Purpose\n\nFoo.\n",
    )
    _write(
        repo_root / "specs" / "components" / SLUG / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n",
    )
    _write(
        repo_root / "specs" / "components" / SLUG / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
    )
    _write(test_file, "def test_x():\n    assert True\n")

    if with_manifest:
        _write(repo_root / "gen" / SLUG / ".provenance.json", json.dumps(COMMITTED_MANIFEST))

    pre = _prelude(log_path, test_file)

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        pre
        + "CHECK_RESULT = " + repr(check_result) + "\n"
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0', 'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0+abcdefabcdef', 'secret_scanner': 'secret_scanner@4.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None, 'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return json.loads(json.dumps(CHECK_RESULT))\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None, 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "BUNDLE = " + repr(SPEC_BUNDLE) + "\n"
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return dict(BUNDLE)\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )
    _write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        pre
        + "LOOP_RESULT = " + repr(LOOP_RESULT) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response', 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3, retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('run_attempts', test_file_exists=os.path.exists(TEST_FILE))\n"
        "    return json.loads(json.dumps(LOOP_RESULT))\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n",
    )
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id, 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash, 'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n",
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', test_file_exists=os.path.exists(TEST_FILE))\n"
        "    return json.loads(json.dumps(REPORT))\n",
    )
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        pre
        + "RESULT = " + repr(LICENSE_SCAN) + "\n"
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return dict(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version')\n"
        "    return RESULT['gate_version']\n",
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        pre
        + "RESULT = " + repr(SECRET_SCAN) + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return json.loads(json.dumps(RESULT))\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    return json.loads(json.dumps(RESULT))\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version')\n"
        "    return RESULT['gate_version']\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )
    _write(
        repo_root / "gen" / "provenance-writer" / "provenance_writer.py",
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
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files')\n"
        "    return {}\n",
    )
    _write(
        repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('check')\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('glossary_judge')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    _log('spec_reviewer_main')\n"
        "    return 0\n",
    )
    return repo_root, log_path, test_file


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _by_fn(calls, name):
    return [c for c in calls if c["fn"] == name]


def test_reauthor_on_miss_deletes_test_before_run_attempts(tmp_path):
    repo_root, log_path, test_file = _setup(tmp_path, MISS_RESULT)
    assert test_file.exists()

    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
         "--repo-root=" + str(repo_root)]
    )

    runs = _by_fn(_calls(log_path), "run_attempts")
    assert len(runs) >= 1
    assert runs[0]["test_file_exists"] is False


def test_reauthor_on_hit_reverifies_with_test_deleted(tmp_path):
    repo_root, log_path, test_file = _setup(tmp_path, HIT_RESULT, with_manifest=True)
    assert test_file.exists()

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
         "--repo-root=" + str(repo_root)]
    )

    calls = _calls(log_path)
    assert code == 0
    verifies = _by_fn(calls, "verify")
    assert len(verifies) >= 1
    assert verifies[0]["test_file_exists"] is False
    assert _by_fn(calls, "run_attempts") == []
    assert len(_by_fn(calls, "write_provenance")) == 1


def test_no_reauthor_on_hit_short_circuits_and_keeps_test(tmp_path):
    repo_root, log_path, test_file = _setup(tmp_path, HIT_RESULT, with_manifest=True)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )

    calls = _calls(log_path)
    assert code == 0
    assert test_file.exists()
    assert _by_fn(calls, "verify") == []
    assert _by_fn(calls, "write_provenance") == []


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    repo_root, log_path, test_file = _setup(tmp_path, MISS_RESULT)

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
         "--repo-root=" + str(repo_root)]
    )

    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    first = lines[0]
    assert first.startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in first
    assert _calls(log_path) == []
    assert test_file.exists()