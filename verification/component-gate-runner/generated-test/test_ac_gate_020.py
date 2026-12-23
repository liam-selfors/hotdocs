# hotdocs-criterion: sha256:9660ccfaec7efb372df6ce0104f40a4b77e7a5bd177ac7ab4fba906b3d7d75a1
import json
import os
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"
TEST_NAMES = ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


VR = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass", "R-FOO-003": "pass"},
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

LS = {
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

SS = {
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

GR = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:" + "0" * 64,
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _prelude(log):
    return (
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry, default=str) + '\\n')\n"
    )


def _make_repo(tmp_path, name, sealed=False, hit=False):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log = tmp_path / (name + "-calls.log")

    # Criteria
    _write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-003.md",
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n",
    )
    _write(
        repo_root / "specs/components/foo/component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "sealed: true\nsource_path: legacy/foo/\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )

    # Generated-test directory
    for n in TEST_NAMES:
        _write(repo_root / T / n, "x = 1\n")

    pre = _prelude(log)
    gen = repo_root / "gen"

    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        pre
        + "SEALED = " + repr(sealed) + "\n"
        + "HIT = " + repr(hit) + "\n"
        + "VR = " + repr(VR) + "\n"
        + "LS = " + repr(LS) + "\n"
        + "SS = " + repr(SS) + "\n"
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0', 'generated_test': 'generated_test@1.0.0',"
        " 'verifier': 'verifier-orchestrator@5.0.0', 'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',"
        " 'secret_scanner': 'secret_scanner@4.0.0', 'generator': 'generator@3.0.0+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "class _Sealed:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'legacy/foo/'\n"
        "        self.source_hash = 'sha256:' + '3' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@5.0.0'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key'})\n"
        "    return _Sealed() if SEALED else None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    if HIT:\n"
        "        return {'hit': True, 'reason': None, 'verification_report': VR, 'license_scan': LS,"
        " 'secret_scan': SS, 'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None, 'license_scan': None,"
        " 'secret_scan': None, 'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': SEALED, 'reason': 'no manifest', 'verification_report': None,"
        " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        pre
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:' + '0' * 64, 'spec': '',"
        " 'interface': '', 'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},"
        " 'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,"
        " 'spec_bundle_parts': {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion'})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',"
        " 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',"
        " 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        gen / "generation-loop" / "generation_loop.py",
        pre
        + "GR = " + repr(GR) + "\n"
        + "VR = " + repr(VR) + "\n"
        + "NAMES = " + repr(TEST_NAMES) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        "    d = os.path.join(str(repo_root), 'verification', 'foo', 'generated-test')\n"
        "    _log({'call': 'run_attempts', 'exists': {n: os.path.exists(os.path.join(d, n)) for n in NAMES}})\n"
        "    return {'passed': True, 'stop_reason': 'passed',"
        " 'attempts': [{'number': 1, 'outcome': 'passed'}],"
        " 'generation_result': GR, 'verification_report': VR,"
        " 'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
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
        "    _log({'call': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,"
        " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        " 'generation': {}, 'verification': None}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,"
        " rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},"
        " 'secret_scan': None, 'not_ready_reasons': []}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        pre
        + "VR = " + repr(VR) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify'})\n"
        "    return VR\n",
    )

    _write(
        gen / "license-scanner" / "license_scanner.py",
        pre
        + "LS = " + repr(LS) + "\n"
        + "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return LS\n"
        "def gate_version(repo_root):\n"
        "    return LS['gate_version']\n",
    )

    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        pre
        + "SS = " + repr(SS) + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return SS\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return dict(SS, scope='precommit')\n"
        "def gate_version(repo_root):\n"
        "    return SS['gate_version']\n"
        "def propose(repo_root):\n"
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
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},"
        " 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    return repo_root, log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def _exists(repo_root, name):
    return (repo_root / T / name).exists()


EXPECTED_REMOVED = [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]


def test_miss_removes_stale_tests_before_run_attempts(tmp_path):
    repo_root, log = _make_repo(tmp_path, "miss", sealed=False, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED

    runs = [c for c in _calls(log) if c["call"] == "run_attempts"]
    assert len(runs) == 1
    exists = runs[0]["exists"]
    assert exists["test_ac_foo_002.py"] is False
    assert exists["test_ac_foo_003.py"] is False

    assert not _exists(repo_root, "test_ac_foo_002.py")
    assert not _exists(repo_root, "test_ac_foo_003.py")
    assert _exists(repo_root, "test_ac_foo_001.py")
    assert _exists(repo_root, "helper.py")


def test_short_circuiting_hit_removes_stale_tests(tmp_path):
    repo_root, log = _make_repo(tmp_path, "hit", sealed=False, hit=True)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED
    assert not _exists(repo_root, "test_ac_foo_002.py")
    assert not _exists(repo_root, "test_ac_foo_003.py")


def test_sealed_component_removes_nothing(tmp_path):
    repo_root, log = _make_repo(tmp_path, "sealed", sealed=True, hit=False)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == []
    for n in TEST_NAMES:
        assert _exists(repo_root, n), n


def test_cli_prints_removed_lines(tmp_path, capsys):
    repo_root, log = _make_repo(tmp_path, "cli", sealed=False, hit=False)

    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out

    assert rc == 0
    lines = out.splitlines()
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines