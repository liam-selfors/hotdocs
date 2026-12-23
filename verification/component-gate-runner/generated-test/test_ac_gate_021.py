# hotdocs-criterion: sha256:7a3b34a0e0808f4c72a9077a31f21f74f841ef784c0c0534b01705f577193dcd
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


MANIFEST = {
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


def _preamble(log_path, t1_path, t2_path):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "T1 = " + repr(str(t1_path)) + "\n"
        "T2 = " + repr(str(t2_path)) + "\n"
        "\n"
        "def _log(name):\n"
        "    entry = {'call': name, 't1': os.path.exists(T1), 't2': os.path.exists(T2)}\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _report():\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criteria': [\n"
        "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test', 'result': 'pass'},\n"
        "            {'id': 'AC-FOO-002', 'covers': 'R-FOO-002', 'kind': 'generated-test', 'result': 'pass'},\n"
        "        ],\n"
        "        'requirement_results': {'R-FOO-001': 'pass', 'R-FOO-002': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.9,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': 9,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def _setup(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    acc = repo_root / "specs" / "components" / "foo" / "acceptance"
    acc.mkdir(parents=True)
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    (acc / "AC-FOO-002.md").write_text(
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: generated-test\n"
    )

    tdir = repo_root / T
    tdir.mkdir(parents=True)
    t1 = tdir / "test_ac_foo_001.py"
    t2 = tdir / "test_ac_foo_002.py"
    t1.write_text("x = 1")
    t2.write_text("x = 1")

    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(json.dumps(MANIFEST))

    pre = _preamble(log_path, t1, t2)

    _write(
        repo_root,
        "provenance-checker",
        pre
        + "CHECK = " + repr(check_result) + "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:a', 'versions': {'python': '3.12'}, 'lockfile_sha256': None}]\n"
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
        "    return dict(CHECK)\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    _write(
        repo_root,
        "spec-bundle-assembler",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        repo_root,
        "generation-loop",
        pre
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts')\n"
        "    gen = {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'model': model,\n"
        "           'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1'},\n"
        "           'model_call_error': None, 'refused': None, 'retry_feedback': None, 'mode': 'single',\n"
        "           'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "            'attempts': [{'number': 1, 'outcome': 'passed'}],\n"
        "            'generation_result': gen, 'verification_report': _report(),\n"
        "            'surface_report': {'ok': True, 'findings': []}}\n",
    )

    _write(
        repo_root,
        "verifier-orchestrator",
        pre
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return _report()\n",
    )

    _write(
        repo_root,
        "license-scanner",
        pre
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n",
    )

    _write(
        repo_root,
        "secret-scanner",
        pre
        + "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'secret_scanner@4.0.0', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0'\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        repo_root,
        "provenance-writer",
        pre
        + "class InvalidSealedInputError(Exception):\n"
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
        "    return {}\n",
    )

    _write(
        repo_root,
        "provenance-tracker",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n",
    )

    _write(
        repo_root,
        "spec-reviewer",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo_root, log_path, t1, t2


def _calls(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _check(reason, code_changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": code_changes,
    }


def test_tests_differ_deletes_changed_test_and_reverifies(tmp_path):
    repo_root, log_path, t1, t2 = _setup(
        tmp_path, _check("tests differ", [T + "test_ac_foo_002.py"])
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert len(verify_calls) >= 1
    for c in verify_calls:
        assert c["t2"] is False
        assert c["t1"] is True
    assert t1.exists()
    assert not t2.exists()
    assert [str(p) for p in field(result, "removed_tests")] == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True
    assert not any(c["call"] == "run_attempts" for c in calls)


def test_records_differ_with_no_changes_reverifies(tmp_path):
    repo_root, log_path, t1, t2 = _setup(tmp_path, _check("records differ", []))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert field(result, "reverified") is True
    assert list(field(result, "removed_tests")) == []
    assert not any(c["call"] == "run_attempts" for c in calls)
    assert t1.exists()
    assert t2.exists()


def test_gen_code_change_is_never_reverified(tmp_path):
    repo_root, log_path, t1, t2 = _setup(
        tmp_path,
        _check("spec_bundle_hash differs", ["gen/foo/foo.py", T + "test_ac_foo_001.py"]),
    )

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _calls(log_path)
    assert not any(c["call"] == "verify" for c in calls)
    run_calls = [c for c in calls if c["call"] == "run_attempts"]
    assert len(run_calls) == 1
    assert run_calls[0]["t1"] is False
    assert [str(p) for p in field(result, "removed_tests")] == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False