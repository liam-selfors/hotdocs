# hotdocs-criterion: sha256:48cf52fb4ad4f69fce2df7adacdf492d695fa1cff65bcbd3d1dc9018e38a3c1c
import os
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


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

REPORT = {
    "component_id": "comp-foo",
    "criteria": [],
    "requirement_results": {},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

LICENSE = {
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

SECRET = {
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
    "spec_bundle_hash": "sha256:ab",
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


def _log_prelude(log):
    return (
        "import os\n"
        "import types\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(line + '\\n')\n"
    )


def build_repo(tmp_path, sealed=False, hit=False):
    repo_root = tmp_path / "repo"
    log = tmp_path / "calls.log"
    repo_root.mkdir()
    log.write_text("")

    _write(
        repo_root / "specs/components/foo/component.md",
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [pipeline-team]\n"
        "depends_on: []\nsealed: true\nsource_path: legacy/foo/\n---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
    )
    _write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\nSomething.\n",
    )
    _write(
        repo_root / "specs/components/foo/acceptance/AC-FOO-003.md",
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n\nSomething.\n",
    )
    for name in ("test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"):
        _write(repo_root / T / name, "x = 1")

    pre = _log_prelude(log)

    hit_result = {
        "hit": True,
        "reason": None,
        "verification_report": REPORT,
        "license_scan": LICENSE,
        "secret_scan": SECRET,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }
    miss_result = {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }

    _write(
        repo_root / "gen/provenance-checker/provenance_checker.py",
        pre
        + "SEALED = " + repr(sealed) + "\n"
        + "HIT = " + repr(hit) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "HIT_RESULT = " + repr(hit_result) + "\n"
        + "MISS_RESULT = " + repr(miss_result) + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key')\n"
        + "    if SEALED:\n"
        + "        return types.SimpleNamespace(owners=['pipeline-team'], source_path='legacy/foo/',"
        + " source_hash='sha256:' + '0' * 64, verifier_version='verifier-orchestrator@5.0.0')\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key')\n"
        + "    return types.SimpleNamespace(spec_bundle_hash='sha256:ab',"
        + " spec_bundle_parts={'spec': 'sha256:01', 'dependency_code': 'sha256:02'},"
        + " gate_versions=dict(GATE_VERSIONS), assets=[], drivers=[])\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance')\n"
        + "    return dict(HIT_RESULT) if HIT else dict(MISS_RESULT)\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance')\n"
        + "    return {'hit': False, 'sealed': True, 'reason': 'no manifest', 'verification_report': None,"
        + " 'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    bundle = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:ab",
        "spec": "",
        "interface": "",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:01", "dependency_code": "sha256:02"},
    }
    _write(
        repo_root / "gen/spec-bundle-assembler/spec_bundle_assembler.py",
        pre
        + "BUNDLE = " + repr(bundle) + "\n"
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble')\n"
        + "    return dict(BUNDLE)\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion')\n"
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',"
        + " 'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',"
        + " 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    _write(
        repo_root / "gen/generation-loop/generation_loop.py",
        pre
        + "T = " + repr(T) + "\n"
        + "GEN = " + repr(GENERATION_RESULT) + "\n"
        + "REPORT = " + repr(REPORT) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',"
        + " 'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,"
        + " retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False, on_attempt=None):\n"
        + "    root = Path(repo_root)\n"
        + "    _log('run_attempts 002=' + repr((root / (T + 'test_ac_foo_002.py')).exists())"
        + " + ' 003=' + repr((root / (T + 'test_ac_foo_003.py')).exists()))\n"
        + "    return {'passed': True, 'stop_reason': 'passed',"
        + " 'attempts': [{'number': 1, 'outcome': 'passed'}],"
        + " 'generation_result': dict(GEN), 'verification_report': dict(REPORT), 'surface_report': None}\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures')\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n",
    )

    _write(
        repo_root / "gen/provenance-tracker/provenance_tracker.py",
        pre
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record')\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-000000', 'component_id': component_id,"
        + " 'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,"
        + " 'generation': {}, 'verification': None}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    return []\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,"
        + " rerun_on_env_drift=False, rerun=None):\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},"
        + " 'secret_scan': None, 'not_ready_reasons': []}\n",
    )

    _write(
        repo_root / "gen/verifier-orchestrator/verifier_orchestrator.py",
        pre
        + "REPORT = " + repr(REPORT) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify')\n"
        + "    return dict(REPORT)\n",
    )

    _write(
        repo_root / "gen/license-scanner/license_scanner.py",
        pre
        + "LICENSE = " + repr(LICENSE) + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan')\n"
        + "    return dict(LICENSE)\n"
        + "def gate_version(repo_root):\n"
        + "    return LICENSE['gate_version']\n",
    )

    _write(
        repo_root / "gen/secret-scanner/secret_scanner.py",
        pre
        + "SECRET = " + repr(SECRET) + "\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan')\n"
        + "    return dict(SECRET)\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    return dict(SECRET, scope='precommit')\n"
        + "def gate_version(repo_root):\n"
        + "    return SECRET['gate_version']\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )

    _write(
        repo_root / "gen/provenance-writer/provenance_writer.py",
        pre
        + "class MissingInputError(Exception):\n"
        + "    pass\n"
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance')\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance')\n"
        + "    return None\n"
        + "def code_files(component_id, repo_root):\n"
        + "    return {}\n",
    )

    _write(
        repo_root / "gen/spec-reviewer/spec_reviewer.py",
        pre
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions')\n"
        + "    return []\n"
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    raise RuntimeError('not used')\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    return lambda term, local_text, glossary_text: None\n"
        + "def main(argv=None):\n"
        + "    return 0\n",
    )

    return repo_root, log


def _read_log(log):
    return [line for line in log.read_text().splitlines() if line]


EXPECTED_REMOVED = [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]


def test_miss_removes_unasked_tests_before_run_attempts(tmp_path):
    repo_root, log = build_repo(tmp_path)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED
    runs = [line for line in _read_log(log) if line.startswith("run_attempts")]
    assert runs == ["run_attempts 002=False 003=False"]
    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert not (repo_root / T / "test_ac_foo_003.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()
    assert (repo_root / T / "helper.py").exists()


def test_hit_removes_unasked_tests(tmp_path):
    repo_root, log = build_repo(tmp_path, hit=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED
    assert not (repo_root / T / "test_ac_foo_002.py").exists()
    assert not (repo_root / T / "test_ac_foo_003.py").exists()
    assert (repo_root / T / "test_ac_foo_001.py").exists()
    assert (repo_root / T / "helper.py").exists()


def test_sealed_removes_nothing(tmp_path):
    repo_root, log = build_repo(tmp_path, sealed=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == []
    for name in ("test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"):
        assert (repo_root / T / name).exists(), name


def test_cli_prints_removed_lines(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path)
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = out.splitlines()
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines