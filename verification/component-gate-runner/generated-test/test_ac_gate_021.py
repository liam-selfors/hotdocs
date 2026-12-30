# hotdocs-criterion: sha256:be3cc4a4e0bd7b9c716cee1c4d81129b1163c305e167168f7a211bb22230b620
import json
from pathlib import Path

import pytest

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


V = {
    "component_id": "comp-foo",
    "criteria": [],
    "requirement_results": {},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": 1.0,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 10,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "containment": "contained by the caller",
    "overall": "pass",
}

L = {
    "component_id": "comp-foo",
    "gate_version": "ls@1",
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

S = {
    "scope": "full",
    "gate_version": "ss@1",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

LOOP = {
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
    "generation_result": {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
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
    },
    "verification_report": V,
    "surface_report": {"ok": True, "findings": []},
}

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


def miss(reason, code_changes):
    return {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": list(code_changes),
        "notes": [],
    }


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def preamble(log):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log)) + "\n"
        "T = " + repr(T) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "def _exists(repo_root, name):\n"
        "    return (Path(repo_root) / T / name).exists()\n"
        "def _copy(value):\n"
        "    return json.loads(json.dumps(value))\n"
    )


def setup_repo(repo_root, check):
    log = repo_root / "calls.log"
    pre = preamble(log)

    # committed manifest
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(MANIFEST))

    # criteria
    for n in ("001", "002"):
        write(
            repo_root / "specs" / "components" / "foo" / "acceptance" / ("AC-FOO-" + n + ".md"),
            "# AC-FOO-" + n + "\n\nCovers: R-FOO-" + n + "\nKind: generated-test\n",
        )

    # committed tests
    for n in ("001", "002"):
        write(repo_root / T / ("test_ac_foo_" + n + ".py"), "x = 1\n")

    gen = repo_root / "gen"

    write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "CHECK = " + repr(check) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key'})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance'})\n"
        "    return _copy(CHECK)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "V = " + repr(V) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log({'fn': 'verify', 't1': _exists(repo_root, 'test_ac_foo_001.py'),\n"
        "          't2': _exists(repo_root, 'test_ac_foo_002.py')})\n"
        "    report = _copy(V)\n"
        "    report['component_id'] = component_id\n"
        "    return report\n",
    )

    write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "LOOP = " + repr(LOOP) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'fn': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'fn': 'run_attempts', 't1': _exists(repo_root, 'test_ac_foo_001.py'),\n"
        "          't2': _exists(repo_root, 'test_ac_foo_002.py')})\n"
        "    return _copy(LOOP)\n",
    )

    write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "L = " + repr(L) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'fn': 'license_scan'})\n"
        "    result = _copy(L)\n"
        "    result['component_id'] = component_id\n"
        "    return result\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n",
    )

    write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "S = " + repr(S) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log({'fn': 'secret_scan'})\n"
        "    return _copy(S)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log({'fn': 'secret_scan_files'})\n"
        "    result = _copy(S)\n"
        "    result['scope'] = 'precommit'\n"
        "    return result\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    write(
        gen / "provenance-writer" / "provenance_writer.py",
        pre
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'fn': 'write_sealed_provenance'})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )

    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'fn': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:e'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'fn': 'assemble_criterion'})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log({'fn': 'criterion_headers'})\n"
        "    return {}\n",
    )

    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log({'fn': 'open_contradictions'})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'fn': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n",
    )

    return log


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(repo_root):
    return component_gate_runner.run_component_gates("comp-foo", repo_root, "m")


def test_tests_differ_deletes_changed_test_then_reverifies(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = setup_repo(repo_root, miss("tests differ", [T + "test_ac_foo_002.py"]))

    result = run(repo_root)
    calls = read_calls(log)

    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert len(verify_calls) >= 1
    for c in verify_calls:
        assert c["t2"] is False
        assert c["t1"] is True
    assert not [c for c in calls if c["fn"] == "run_attempts"]

    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()

    assert field(result, "removed_tests") == [T + "test_ac_foo_002.py"]
    assert field(result, "reverified") is True


def test_records_differ_with_no_code_changes_reverifies(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = setup_repo(repo_root, miss("records differ", []))

    result = run(repo_root)
    calls = read_calls(log)

    assert not [c for c in calls if c["fn"] == "run_attempts"]
    assert field(result, "reverified") is True
    assert field(result, "removed_tests") == []
    assert (repo_root / T / "test_ac_foo_001.py").exists()
    assert (repo_root / T / "test_ac_foo_002.py").exists()


def test_gen_code_change_is_not_reverified_and_changed_test_is_removed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = setup_repo(
        repo_root,
        miss("spec_bundle_hash differs", ["gen/foo/foo.py", T + "test_ac_foo_001.py"]),
    )

    result = run(repo_root)
    calls = read_calls(log)

    assert not [c for c in calls if c["fn"] == "verify"]
    loop_calls = [c for c in calls if c["fn"] == "run_attempts"]
    assert len(loop_calls) == 1
    assert loop_calls[0]["t1"] is False

    assert field(result, "removed_tests") == [T + "test_ac_foo_001.py"]
    assert field(result, "reverified") is False