# hotdocs-criterion: sha256:f6d038eaf5a0ce99657194881e8bef95e94b4540d6485eeabf82ec100b4bda13
import json
from pathlib import Path

import component_gate_runner


RUN_MARKER = "STANDIN-RUN-ATTEMPTS-CALLED"

CAUSE_LINE = (
    "comp-foo: baz, reached through bar, changed its code since the record; "
    "running its committed tests"
)
REGEN_LINE = "comp-foo: 2 tests fail after baz changed; regenerating"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "import sys\n"
    "import types\n"
    "\n"
    "def _get(value, name, default=None):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name, default)\n"
    "    return getattr(value, name, default)\n"
    "\n"
    "def _log(fn, **data):\n"
    "    data['fn'] = fn\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(data, default=repr) + '\\n')\n"
    "\n"
    "def V(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
    "def L(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "def S():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
)

CHECKER_BODY = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', component_id=component_id)\n"
    "    return types.SimpleNamespace(\n"
    "        spec_bundle_hash='sha256:h',\n"
    "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        gate_versions={'verifier': 'v@1'},\n"
    "        assets=[],\n"
    "        drivers=[],\n"
    "        indirect_code=dict(KEY_INDIRECT),\n"
    "        testing_hash='sha256:t',\n"
    "    )\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': V(component_id),\n"
    "        'license_scan': L(component_id),\n"
    "        'secret_scan': S(),\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', component_id=component_id)\n"
    "    return {\n"
    "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "        'owners': None, 'source_hash': None, 'written_at': None,\n"
    "    }\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', component_id=component_id, mode=mode)\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': '', 'interface': '', 'constraints': '',\n"
    "        'dependency_interfaces': {}, 'dependency_context': {},\n"
    "        'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': dict(KEY_INDIRECT),\n"
    "        'testing_hash': 'sha256:t',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
    "    return {\n"
    "        'component_id': component_id, 'criterion_id': criterion_id,\n"
    "        'covers': '', 'criterion_text': '', 'requirement_text': '',\n"
    "        'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "        'testing': '', 'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log('criterion_headers', component_id=component_id)\n"
    "    return {}\n"
)

LOOP_BODY = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    sys.stderr.write(RUN_MARKER + '\\n')\n"
    "    _log('run_attempts', component_id=component_id, model=model)\n"
    "    return {\n"
    "        'passed': True,\n"
    "        'stop_reason': 'passed',\n"
    "        'attempts': [{\n"
    "            'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "            'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "            'failed_requirements': [], 'transcript_sha256': None,\n"
    "            'reauthored_tests': [],\n"
    "        }],\n"
    "        'generation_result': {\n"
    "            'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'model': 'm', 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'files': {'foo.py': 'x = 1\\n'}, 'model_call_error': None,\n"
    "            'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
    "            'isolation': None,\n"
    "        },\n"
    "        'verification_report': V(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', model=model, seed=seed)\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', component_id=component_id, repo_root=str(repo_root),\n"
    "         judge_is_none=judge is None, test_author_is_none=test_author is None,\n"
    "         mutate=mutate)\n"
    "    report = V(component_id)\n"
    "    report.update(VERIFY_REPORT)\n"
    "    return report\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', component_id=component_id)\n"
    "    return L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_BODY = (
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files')\n"
    "    result = S()\n"
    "    result['scope'] = 'precommit'\n"
    "    return result\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_BODY = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_provenance', component_id=component_id,\n"
    "         indirect_code=_get(inputs, 'indirect_code'),\n"
    "         testing_hash=_get(inputs, 'testing_hash'))\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', component_id=component_id)\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record', component_id=component_id)\n"
    "    return {\n"
    "        'attempt_id': '2026-10-25T14:32:01Z-a1b2c3',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-10-25T14:32:01Z',\n"
    "        'spec_bundle_hash': spec_bundle_hash,\n"
    "        'generation': {},\n"
    "        'verification': None,\n"
    "    }\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', component_id=component_id)\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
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

STANDINS = [
    ("provenance-checker", "provenance_checker", CHECKER_BODY),
    ("spec-bundle-assembler", "spec_bundle_assembler", ASSEMBLER_BODY),
    ("generation-loop", "generation_loop", LOOP_BODY),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER_BODY),
    ("license-scanner", "license_scanner", LICENSE_BODY),
    ("secret-scanner", "secret_scanner", SECRET_BODY),
    ("provenance-writer", "provenance_writer", WRITER_BODY),
    ("provenance-tracker", "provenance_tracker", TRACKER_BODY),
    ("spec-reviewer", "spec_reviewer", REVIEWER_BODY),
]


def _component_md(comp_id, title, depends_on):
    return (
        "---\n"
        "id: " + comp_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + ", ".join(depends_on) + "]\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )


def _failing_criterion(n, origin, message):
    return {
        "id": "AC-FOO-00" + str(n),
        "covers": "R-FOO-00" + str(n),
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": message, "expected": 1, "actual": 2},
        "failure_origin": origin,
    }


def _setup(tmp_path, key_indirect, verify_report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")

    config = (
        "LOG = " + repr(str(log)) + "\n"
        "RUN_MARKER = " + repr(RUN_MARKER) + "\n"
        "KEY_INDIRECT = " + repr(key_indirect) + "\n"
        "VERIFY_REPORT = " + repr(verify_report) + "\n"
        "\n"
    )
    for slug, module, body in STANDINS:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module + ".py")).write_text(config + PRELUDE + body)

    for slug, title, deps in [
        ("foo", "Foo", ["comp-bar"]),
        ("bar", "Bar", ["comp-baz"]),
        ("baz", "Baz", []),
    ]:
        d = repo_root / "specs" / "components" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "component.md").write_text(_component_md("comp-" + slug, title, deps))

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
        "testing_hash": "sha256:t",
        "indirect_code": {"baz": "sha256:old"},
    }
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True, exist_ok=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest, indent=2))

    assert not (repo_root / "specs" / "components" / "foo" / "testing.md").exists()
    return repo_root, log


def _calls(log, fn=None):
    entries = []
    for line in Path(log).read_text().splitlines():
        if line.strip():
            entries.append(json.loads(line))
    if fn is None:
        return entries
    return [e for e in entries if e["fn"] == fn]


NEW_KEY = {"baz": "sha256:new"}


def test_pass_refreshes_record(tmp_path, capsys):
    repo_root, log = _setup(tmp_path, NEW_KEY, {"overall": "pass"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err = capsys.readouterr().err

    verify_calls = _calls(log, "verify")
    assert len(verify_calls) == 1
    assert verify_calls[0]["mutate"] is False
    assert verify_calls[0]["judge_is_none"] is True
    assert verify_calls[0]["test_author_is_none"] is True

    assert _calls(log, "run_attempts") == []
    assert _calls(log, "make_closures") == []

    writes = _calls(log, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["indirect_code"] == {"baz": "sha256:new"}

    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "indirect dependency code differs"
    assert CAUSE_LINE in err.splitlines()


def test_implementation_failure_regenerates(tmp_path, capsys):
    report = {
        "overall": "fail",
        "criteria": [
            _failing_criterion(1, "implementation", "a failed"),
            _failing_criterion(2, "implementation", "b failed"),
        ],
    }
    repo_root, log = _setup(tmp_path, NEW_KEY, report)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err = capsys.readouterr().err
    lines = err.splitlines()

    assert REGEN_LINE in lines
    assert RUN_MARKER in lines
    assert lines.index(REGEN_LINE) < lines.index(RUN_MARKER)

    assert len(_calls(log, "run_attempts")) == 1

    notes = field(result, "notes")
    assert REGEN_LINE in notes


def test_reverify_only_refuses(tmp_path, capsys):
    report = {
        "overall": "fail",
        "criteria": [
            _failing_criterion(1, "implementation", "a failed"),
            _failing_criterion(2, "implementation", "b failed"),
        ],
    }
    repo_root, log = _setup(tmp_path, NEW_KEY, report)

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True
    )
    capsys.readouterr()

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == "indirect dependency code differs: 2 tests fail"
    assert _calls(log, "write_provenance") == []
    assert _calls(log, "run_attempts") == []


def test_environment_failure_blocks(tmp_path, capsys):
    report = {
        "overall": "fail",
        "criteria": [_failing_criterion(1, "environment", "node not found")],
    }
    repo_root, log = _setup(tmp_path, NEW_KEY, report)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    capsys.readouterr()

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "environment_failed"
    assert field(result, "miss_reason") == (
        "indirect dependency code differs: tests fail in this environment (node not found)"
    )
    assert _calls(log, "run_attempts") == []


def test_equal_indirect_code_is_a_hit(tmp_path, capsys):
    repo_root, log = _setup(tmp_path, {"baz": "sha256:old"}, {"overall": "pass"})

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    capsys.readouterr()

    assert field(result, "provenance_hit") is True
    assert _calls(log, "verify") == []