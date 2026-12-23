# hotdocs-criterion: sha256:e2236ae35966ef971701087f7ed793bf9a2f2340f334c639d06bc6717371a3f3
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_REL = "verification/foo/generated-test/test_ac_foo_001.py"


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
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
    "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                "adapter_sha256": "sha256:00", "versions": {"python": "3.12.4"},
                "lockfile_sha256": None}],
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

MISS_RESULT = {
    "hit": False,
    "reason": "spec changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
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
}


COMMON = (
    "import json\n"
    "import os\n"
    "\n"
    "def _log(name):\n"
    "    rec = {'call': name, 'test_exists': os.path.exists(TEST_FILE)}\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(rec) + '\\n')\n"
    "\n"
)


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@5.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@4.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
    "                        'adapter_sha256': 'sha256:00', 'versions': {'python': '3.12.4'},\n"
    "                        'lockfile_sha256': None}]\n"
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
    "    return RESULT\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance')\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble')\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion')\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts')\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [], 'error_category': None,\n"
    "               'surface_ok': True, 'overall': 'pass', 'failed_requirements': [],\n"
    "               'transcript_sha256': None, 'reauthored_tests': []}\n"
    "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
    "            'generation_result': GENERATION_RESULT, 'verification_report': REPORT,\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures')\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return REPORT\n"
)

LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan')\n"
    "    return LICENSE\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return LICENSE['gate_version']\n"
)

SECRET_SCANNER = (
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return SECRET\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    return SECRET\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return SECRET['gate_version']\n"
    "\n"
    "def propose(repo_root):\n"
    "    _log('propose')\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

PROVENANCE_WRITER = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance')\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance')\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    _log('code_files')\n"
    "    return {}\n"
)

PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record')\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    _log('check_readiness')\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    _log('last_requirement_failures')\n"
    "    return []\n"
)

SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions')\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('check')\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build(repo_root, provenance_result, with_manifest):
    log = repo_root / "calls.log"
    test_file = repo_root / TEST_REL
    header = (
        "LOG = " + repr(str(log)) + "\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "RESULT = " + repr(provenance_result) + "\n"
        "REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "LICENSE = " + repr(LICENSE_SCAN) + "\n"
        "SECRET = " + repr(SECRET_SCAN) + "\n"
        "GENERATION_RESULT = " + repr(GENERATION_RESULT) + "\n"
    )
    modules = {
        "provenance-checker": PROVENANCE_CHECKER,
        "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER,
        "generation-loop": GENERATION_LOOP,
        "verifier-orchestrator": VERIFIER_ORCHESTRATOR,
        "license-scanner": LICENSE_SCANNER,
        "secret-scanner": SECRET_SCANNER,
        "provenance-writer": PROVENANCE_WRITER,
        "provenance-tracker": PROVENANCE_TRACKER,
        "spec-reviewer": SPEC_REVIEWER,
    }
    for slug, body in modules.items():
        module_name = slug.replace("-", "_")
        write(repo_root / "gen" / slug / (module_name + ".py"), header + COMMON + body)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
        "A fixture component.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n",
    )
    write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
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
    write(test_file, "def test_placeholder():\n    assert True\n")

    if with_manifest:
        manifest = {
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
        write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))
    return log, test_file


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_reauthor_on_miss_deletes_test_before_run_attempts(tmp_path):
    log, test_file = build(tmp_path, MISS_RESULT, with_manifest=False)
    component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(tmp_path),
    ])
    calls = read_calls(log)
    run_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert run_calls, calls
    assert run_calls[0]["test_exists"] is False


def test_reauthor_on_hit_reverifies_with_test_deleted(tmp_path):
    log, test_file = build(tmp_path, HIT_RESULT, with_manifest=True)
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
        "--repo-root=" + str(tmp_path),
    ])
    calls = read_calls(log)
    assert rc == 0, calls
    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert verify_calls, calls
    assert verify_calls[0]["test_exists"] is False
    assert not [c for c in calls if c["call"] == "run_attempts"]
    assert len([c for c in calls if c["call"] == "write_provenance"]) == 1


def test_hit_without_reauthor_keeps_test_and_short_circuits(tmp_path):
    log, test_file = build(tmp_path, HIT_RESULT, with_manifest=True)
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--repo-root=" + str(tmp_path),
    ])
    calls = read_calls(log)
    assert rc == 0, calls
    assert test_file.exists()
    assert not [c for c in calls if c["call"] == "verify"]
    assert not [c for c in calls if c["call"] == "write_provenance"]


def test_reauthor_unknown_criterion_is_usage_error(tmp_path, capsys):
    log, test_file = build(tmp_path, HIT_RESULT, with_manifest=True)
    capsys.readouterr()
    rc = component_gate_runner.main([
        "generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-009",
        "--repo-root=" + str(tmp_path),
    ])
    err = capsys.readouterr().err
    assert rc == 2
    lines = err.splitlines()
    assert lines, err
    assert lines[0].startswith("usage error: ")
    assert "AC-FOO-009 is not a generated-test criterion of comp-foo" in lines[0]
    assert read_calls(log) == []
    assert test_file.exists()