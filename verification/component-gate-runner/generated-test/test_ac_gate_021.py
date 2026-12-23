# hotdocs-criterion: sha256:7c061607c508d6efc248035dac002d4aacd61f804d6d272fa89b6ef7fd0bd06c
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _tests(repo_root):\n"
    "    base = Path(repo_root) / 'verification' / 'foo' / 'generated-test'\n"
    "    return {\n"
    "        't001': (base / 'test_ac_foo_001.py').exists(),\n"
    "        't002': (base / 'test_ac_foo_002.py').exists(),\n"
    "    }\n"
    "\n"
    "def _report():\n"
    "    return {\n"
    "        'component_id': 'comp-foo',\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 0.92,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 25,\n"
    "        'mutation_killed': 23,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
)


PROVENANCE_CHECKER = (
    "class _Key:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {\n"
    "            'compiler': 'criterion-compiler@1.0.0',\n"
    "            'generated_test': 'generated_test@1.0.0',\n"
    "            'verifier': 'verifier-orchestrator@2.0.0',\n"
    "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'secret_scanner': 'secret_scanner@0.0.0',\n"
    "            'generator': 'generator@3.0.0+v11',\n"
    "        }\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key'})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key'})\n"
    "    return _Key()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance'})\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': REASON,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': list(CODE_CHANGES),\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'fn': 'check_sealed_provenance'})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)


SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'fn': 'assemble'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:abc',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'fn': 'assemble_criterion'})\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
)


GENERATION_LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    entry = {'fn': 'run_attempts'}\n"
    "    entry.update(_tests(repo_root))\n"
    "    _log(entry)\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{'number': 1, 'outcome': 'passed'}],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:abc',\n"
    "            'model': model, 'prompt_version': 'v12', 'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': _report(),\n"
    "        'surface_report': None,\n"
    "    }\n"
)


VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    entry = {'fn': 'verify'}\n"
    "    entry.update(_tests(repo_root))\n"
    "    _log(entry)\n"
    "    return _report()\n"
)


LICENSE_SCANNER = (
    "def _result(component_id):\n"
    "    return {'component_id': component_id,\n"
    "            'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
    "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
    "            'similarity_score': None, 'block_threshold': None,\n"
    "            'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan'})\n"
    "    return _result(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)


SECRET_SCANNER = (
    "def _result(scope):\n"
    "    return {'scope': scope, 'gate_version': 'secret_scanner@0.0.0',\n"
    "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
    "            'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    "    return _result('full')\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return _result('precommit')\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@0.0.0'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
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
    "    _log({'fn': 'write_provenance'})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record'})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)


SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions'})\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
    "            'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build(tmp_path, reason, code_changes):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")
    header = "LOG = " + repr(str(log)) + "\n" + COMMON

    fakes = {
        ("provenance-checker", "provenance_checker"): (
            "REASON = " + repr(reason) + "\n"
            + "CODE_CHANGES = " + repr(list(code_changes)) + "\n"
            + PROVENANCE_CHECKER
        ),
        ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
        ("generation-loop", "generation_loop"): GENERATION_LOOP,
        ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
        ("license-scanner", "license_scanner"): LICENSE_SCANNER,
        ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
        ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
        ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
        ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
    }
    for (slug, module), body in fakes.items():
        _write(repo_root / "gen" / slug / (module + ".py"), header + body)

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
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    _write(acc / "AC-FOO-001.md",
           "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n")
    _write(acc / "AC-FOO-002.md",
           "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n")

    _write(repo_root / T / "test_ac_foo_001.py", "x = 1\n")
    _write(repo_root / T / "test_ac_foo_002.py", "x = 1\n")
    return repo_root, log


def _calls(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _named(calls, name):
    return [c for c in calls if c["fn"] == name]


def test_tests_differ_deletes_changed_test_and_reverifies(tmp_path):
    repo_root, log = _build(tmp_path, "tests differ", [T + "test_ac_foo_002.py"])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    verifies = _named(calls, "verify")
    assert len(verifies) == 1
    assert verifies[0]["t002"] is False
    assert verifies[0]["t001"] is True
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True
    assert _named(calls, "run_attempts") == []


def test_records_differ_with_no_code_changes_reverifies(tmp_path):
    repo_root, log = _build(tmp_path, "records differ", [])

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    assert field(result, "reverified") is True
    assert list(field(result, "removed_tests")) == []
    assert _named(calls, "run_attempts") == []


def test_code_change_under_gen_is_never_reverified(tmp_path):
    repo_root, log = _build(
        tmp_path,
        "spec_bundle_hash differs",
        ["gen/foo/foo.py", T + "test_ac_foo_001.py"],
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log)
    assert _named(calls, "verify") == []
    runs = _named(calls, "run_attempts")
    assert len(runs) == 1
    assert runs[0]["t001"] is False
    assert list(field(result, "removed_tests")) == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False