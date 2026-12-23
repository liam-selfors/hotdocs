# hotdocs-criterion: sha256:75803c489e1b3cbc12df6b83ec9bd7deb1e0ed85a5d2b09b93b10c9b7e19b8a8
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "generator": "generator@3.0.0+v11",
}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

HIT = {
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


def header(log):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "from types import SimpleNamespace\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "VERIFICATION_REPORT = " + repr(VERIFICATION_REPORT) + "\n"
        "LICENSE_SCAN = " + repr(LICENSE_SCAN) + "\n"
        "SECRET_SCAN = " + repr(SECRET_SCAN) + "\n"
        "GENERATION_RESULT = " + repr(GENERATION_RESULT) + "\n"
        "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        "T = " + repr(T) + "\n"
        "def _exists(repo_root):\n"
        "    base = Path(repo_root)\n"
        "    return {name: (base / T / name).exists() for name in "
        "['test_ac_foo_001.py', 'test_ac_foo_002.py', 'test_ac_foo_003.py', 'helper.py']}\n"
    )


def checker_source(log, sealed, result):
    return header(log) + (
        "SEALED = " + repr(sealed) + "\n"
        "RESULT = " + repr(result) + "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key'})\n"
        "    if SEALED:\n"
        "        return SimpleNamespace(owners=['pipeline-team'], source_path='legacy/foo/',\n"
        "            source_hash='sha256:' + '0' * 64, verifier_version='verifier-orchestrator@2.0.0')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return SimpleNamespace(spec_bundle_hash='sha256:abc',\n"
        "        spec_bundle_parts={'spec': 'sha256:a', 'dependency_code': 'sha256:b'},\n"
        "        gate_versions=dict(GATE_VERSIONS), assets=[], drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'exists': _exists(repo_root)})\n"
        "    return dict(RESULT)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no_manifest', 'verification_report': None,\n"
        "        'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "        'written_at': None}\n"
    )


def assembler_source(log):
    return header(log) + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble'})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': 's',\n"
        "        'interface': 'i', 'constraints': '', 'dependency_interfaces': {},\n"
        "        'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "        'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:a', 'dependency_code': 'sha256:b'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise AssertionError('not expected')\n"
    )


def loop_source(log):
    return header(log) + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset',\n"
        "    'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "        retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "        on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'exists': _exists(repo_root)})\n"
        "    return {'passed': True, 'stop_reason': 'passed',\n"
        "        'attempts': [{'number': 1, 'outcome': 'passed'}],\n"
        "        'generation_result': dict(GENERATION_RESULT),\n"
        "        'verification_report': dict(VERIFICATION_REPORT),\n"
        "        'surface_report': {'ok': True, 'findings': []}}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    )


def tracker_source(log):
    return header(log) + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record'})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        "        'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': dict(GENERATION_RESULT), 'verification': dict(VERIFICATION_REPORT)}\n"
    )


def verifier_source(log):
    return header(log) + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify'})\n"
        "    return dict(VERIFICATION_REPORT)\n"
    )


def license_source(log):
    return header(log) + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan'})\n"
        "    return dict(LICENSE_SCAN)\n"
        "def gate_version(repo_root):\n"
        "    return LICENSE_SCAN['gate_version']\n"
    )


def secret_source(log):
    return header(log) + (
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return dict(SECRET_SCAN)\n"
        "def gate_version(repo_root):\n"
        "    return SECRET_SCAN['gate_version']\n"
    )


def writer_source(log):
    return header(log) + (
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance'})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )


def reviewer_source(log):
    return header(log) + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions'})\n"
        "    return []\n"
    )


def build_repo(tmp_path, name, sealed=False, result=MISS):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log = tmp_path / (name + "-log.jsonl")
    log.write_text("")

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    (comp / "acceptance" / "AC-FOO-003.md").write_text(
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n"
    )

    tdir = repo_root / T
    tdir.mkdir(parents=True)
    for fname in ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]:
        (tdir / fname).write_text("x = 1")

    fakes = {
        ("provenance-checker", "provenance_checker"): checker_source(log, sealed, result),
        ("spec-bundle-assembler", "spec_bundle_assembler"): assembler_source(log),
        ("generation-loop", "generation_loop"): loop_source(log),
        ("provenance-tracker", "provenance_tracker"): tracker_source(log),
        ("verifier-orchestrator", "verifier_orchestrator"): verifier_source(log),
        ("license-scanner", "license_scanner"): license_source(log),
        ("secret-scanner", "secret_scanner"): secret_source(log),
        ("provenance-writer", "provenance_writer"): writer_source(log),
        ("spec-reviewer", "spec_reviewer"): reviewer_source(log),
    }
    for (slug, module), source in fakes.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(source)
    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def present(repo_root, fname):
    return (repo_root / T / fname).exists()


def test_miss_removes_tests_no_generated_test_criterion_asks_for(tmp_path):
    repo_root, log = build_repo(tmp_path, "miss")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "removed_tests") == [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]

    entries = read_log(log)
    runs = [e for e in entries if e["call"] == "run_attempts"]
    assert len(runs) == 1
    exists = runs[0]["exists"]
    assert exists["test_ac_foo_002.py"] is False
    assert exists["test_ac_foo_003.py"] is False
    assert exists["test_ac_foo_001.py"] is True
    assert exists["helper.py"] is True

    assert not present(repo_root, "test_ac_foo_002.py")
    assert not present(repo_root, "test_ac_foo_003.py")
    assert present(repo_root, "test_ac_foo_001.py")
    assert present(repo_root, "helper.py")


def test_short_circuiting_hit_removes_same_tests(tmp_path):
    repo_root, log = build_repo(tmp_path, "hit", result=HIT)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "provenance_hit") is True
    assert field(result, "removed_tests") == [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]
    assert not present(repo_root, "test_ac_foo_002.py")
    assert not present(repo_root, "test_ac_foo_003.py")
    assert present(repo_root, "test_ac_foo_001.py")
    assert present(repo_root, "helper.py")
    assert not [e for e in read_log(log) if e["call"] == "run_attempts"]


def test_sealed_component_removes_nothing(tmp_path):
    repo_root, log = build_repo(tmp_path, "sealed", sealed=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "removed_tests") == []
    for fname in ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]:
        assert present(repo_root, fname), fname
    calls = [e["call"] for e in read_log(log)]
    assert "verify" in calls
    assert "run_attempts" not in calls


def test_main_prints_removed_lines(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, "cli")
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = out.splitlines()
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines
    assert not present(repo_root, "test_ac_foo_002.py")
    assert not present(repo_root, "test_ac_foo_003.py")
    assert present(repo_root, "test_ac_foo_001.py")
    assert present(repo_root, "helper.py")