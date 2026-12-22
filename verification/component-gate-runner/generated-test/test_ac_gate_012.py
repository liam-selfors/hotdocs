# hotdocs-criterion: sha256:be01541403df186fb65dc457ccc03877fc63ed690275e740921e856f6516ddc8
import json
from pathlib import Path

import component_gate_runner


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

MISS_RESULT = {
    "hit": False,
    "reason": "spec changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
}

HIT_RESULT = {
    "hit": True,
    "reason": None,
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "environment_changes": [],
}

COMMON = (
    "import json\n"
    "import os\n"
    "\n"
    "def _log(fn):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps({'fn': fn, 'exists': os.path.exists(TEST_FILE)}) + '\\n')\n"
    "\n"
)

CHECKER_BODY = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@4.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key')\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key')\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance')\n"
    "    return json.loads(json.dumps(CHECK_RESULT))\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:aa', 'dependency_code': 'sha256:bb'}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts')\n"
    "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
    "           'prompt_version': 'v1', 'cache_hit': False, 'files': {},\n"
    "           'model_call_error': {'category': 'network', 'message': 'down'},\n"
    "           'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "           'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "    attempt = {'number': 1, 'outcome': 'generation_failed', 'retry_feedback': [],\n"
    "               'error_category': 'network', 'surface_ok': None, 'overall': None,\n"
    "               'failed_requirements': [], 'transcript_sha256': None, 'reauthored_tests': []}\n"
    "    return {'passed': False, 'stop_reason': 'not_retried', 'attempts': [attempt],\n"
    "            'generation_result': gen, 'verification_report': None, 'surface_report': None}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

VERIFIER_BODY_PREFIX = "GATE_VERSION = 'verifier-orchestrator@5.0.0'\nDEFAULT_TEST_TIMEOUT = 300.0\n"

VERIFIER_BODY = (
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return json.loads(json.dumps(REPORT))\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return json.loads(json.dumps(RESULT))\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return RESULT['gate_version']\n"
)

SECRET_BODY = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return json.loads(json.dumps(RESULT))\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return RESULT['gate_version']\n"
)

WRITER_BODY = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report,\n"
    "                         spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
)

MANIFEST = {
    "spec_bundle_hash": "sha256:abc",
    "spec_bundle_parts": {"spec": "sha256:aa", "dependency_code": "sha256:bb"},
    "model_pin": "m0",
    "prompt_version": "v9",
    "retry_feedback": None,
    "generation": {
        "mode": "agentic",
        "generator_version": "g@1",
        "transcript_sha256": None,
        "turns": 4,
        "tool_calls": 7,
        "isolation": "seatbelt",
    },
    "attempts": 2,
    "attempt_history": [{"number": 1, "outcome": "passed"}],
    "pipeline_version": "v1",
    "gate_versions": {},
    "provenance_hit": False,
    "generated_at": "2026-01-01T00:00:00Z",
    "verification_run_id": "foo-attempt-2",
    "verification_report": VERIFICATION_REPORT,
    "license_scan": LICENSE_SCAN,
    "secret_scan": SECRET_SCAN,
    "assets": [],
    "drivers": [],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build(repo_root, check_result):
    repo_root.mkdir(parents=True, exist_ok=True)
    log = repo_root / "calls.log"
    test_file = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
    header = "LOG = " + repr(str(log)) + "\n" + "TEST_FILE = " + repr(str(test_file)) + "\n"
    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        header + COMMON + "CHECK_RESULT = " + repr(check_result) + "\n\n" + CHECKER_BODY,
    )
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", header + COMMON + ASSEMBLER_BODY)
    _write(gen / "generation-loop" / "generation_loop.py", header + COMMON + LOOP_BODY)
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header + COMMON + VERIFIER_BODY_PREFIX + "REPORT = " + repr(VERIFICATION_REPORT) + "\n\n" + VERIFIER_BODY,
    )
    _write(
        gen / "license-scanner" / "license_scanner.py",
        header + COMMON + "RESULT = " + repr(LICENSE_SCAN) + "\n\n" + LICENSE_BODY,
    )
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        header + COMMON + "RESULT = " + repr(SECRET_SCAN) + "\n\n" + SECRET_BODY,
    )
    _write(gen / "provenance-writer" / "provenance_writer.py", header + COMMON + WRITER_BODY)
    _write(gen / "provenance-tracker" / "provenance_tracker.py", header + COMMON + TRACKER_BODY)
    _write(gen / "spec-reviewer" / "spec_reviewer.py", header + COMMON + REVIEWER_BODY)

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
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
        "Foo does foo.\n",
    )
    _write(comp / "requirements" / "R-FOO-001.md", "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n")
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )
    _write(test_file, "def test_x():\n    assert True\n")
    _write(gen / "foo" / ".provenance.json", json.dumps(MANIFEST))
    return log, test_file


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_miss_deletes_reauthored_test_before_run_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    log, test_file = _build(repo_root, MISS_RESULT)
    component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001", "--repo-root=" + str(repo_root)]
    )
    calls = _calls(log)
    run_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert run_calls, calls
    assert run_calls[0]["exists"] is False


def test_hit_with_reauthor_reverifies_after_deleting(tmp_path):
    repo_root = tmp_path / "repo"
    log, test_file = _build(repo_root, HIT_RESULT)
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001", "--repo-root=" + str(repo_root)]
    )
    calls = _calls(log)
    assert rc == 0, calls
    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert verify_calls, calls
    assert verify_calls[0]["exists"] is False
    assert not [c for c in calls if c["fn"] == "run_attempts"]
    assert len([c for c in calls if c["fn"] == "write_provenance"]) == 1


def test_hit_without_reauthor_keeps_test_and_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    log, test_file = _build(repo_root, HIT_RESULT)
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    calls = _calls(log)
    assert rc == 0, calls
    assert test_file.exists()
    assert not [c for c in calls if c["fn"] == "verify"]
    assert not [c for c in calls if c["fn"] == "write_provenance"]


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    log, test_file = _build(repo_root, HIT_RESULT)
    capsys.readouterr()
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009", "--repo-root=" + str(repo_root)]
    )
    captured = capsys.readouterr()
    assert rc == 2
    lines = captured.err.splitlines()
    assert lines, captured.err
    assert lines[0].startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in lines[0]
    assert _calls(log) == []