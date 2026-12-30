# hotdocs-criterion: sha256:22472333239d00c6a1b0e6518e58051e8146b8a239c7638470fb7f4561c9cdc4
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "import types\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _V(component_id):\n"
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
    "def _L(component_id):\n"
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
    "def _S():\n"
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


PROVENANCE_CHECKER = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'call': 'current_sealed_key'})\n"
    "    if MODE == 'sealed':\n"
    "        return types.SimpleNamespace(\n"
    "            owners=['pipeline-team'],\n"
    "            source_path='pipeline/foo/',\n"
    "            source_hash='sha256:k',\n"
    "            verifier_version='verifier-orchestrator@2.0.0',\n"
    "        )\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'call': 'current_provenance_key'})\n"
    "    return types.SimpleNamespace(\n"
    "        spec_bundle_hash='sha256:h',\n"
    "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        gate_versions={'verifier': 'v@1'},\n"
    "        assets=[],\n"
    "        drivers=[],\n"
    "        indirect_code={},\n"
    "        testing_hash='sha256:e',\n"
    "    )\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'call': 'check_provenance'})\n"
    "    if MODE == 'hit':\n"
    "        return {\n"
    "            'hit': True,\n"
    "            'reason': None,\n"
    "            'verification_report': _V(component_id),\n"
    "            'license_scan': _L(component_id),\n"
    "            'secret_scan': _S(),\n"
    "            'environment_changes': [],\n"
    "            'environment_error': None,\n"
    "            'code_changes': [],\n"
    "            'notes': [],\n"
    "        }\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'reason': 'no manifest',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'call': 'check_sealed_provenance'})\n"
    "    return {\n"
    "        'hit': True,\n"
    "        'sealed': True,\n"
    "        'reason': None,\n"
    "        'verification_report': {'overall': 'pass'},\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'owners': ['pipeline-team'],\n"
    "        'source_hash': 'sha256:k',\n"
    "        'written_at': '2026-01-01T00:00:00Z',\n"
    "    }\n"
)


SPEC_BUNDLE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'call': 'assemble'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'spec': 'spec',\n"
    "        'interface': 'interface',\n"
    "        'constraints': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'dependency_context': {},\n"
    "        'dependency_usage': {},\n"
    "        'vars': {},\n"
    "        'glossary': '',\n"
    "        'hint_code': None,\n"
    "        'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "        'indirect_code': {},\n"
    "        'testing_hash': 'sha256:e',\n"
    "    }\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'call': 'assemble_criterion'})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criterion_id': criterion_id,\n"
    "        'covers': '',\n"
    "        'criterion_text': '',\n"
    "        'requirement_text': '',\n"
    "        'interface': '',\n"
    "        'glossary': '',\n"
    "        'dependency_interfaces': {},\n"
    "        'testing': '',\n"
    "        'fixtures': {},\n"
    "    }\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log({'call': 'criterion_headers'})\n"
    "    return {'AC-FOO-001': 'x = 1'}\n"
)


GENERATION_LOOP = (
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    t = Path(repo_root) / 'verification' / 'foo' / 'generated-test'\n"
    "    _log({\n"
    "        'call': 'run_attempts',\n"
    "        'exists_002': (t / 'test_ac_foo_002.py').exists(),\n"
    "        'exists_003': (t / 'test_ac_foo_003.py').exists(),\n"
    "    })\n"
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
    "        'verification_report': _V(component_id),\n"
    "        'surface_report': {'ok': True, 'findings': []},\n"
    "    }\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'call': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)


PROVENANCE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'call': 'write_attempt_record'})\n"
    "    return {\n"
    "        'attempt_id': '2026-01-01T00:00:00Z-a1b2c3',\n"
    "        'component_id': component_id,\n"
    "        'timestamp': '2026-01-01T00:00:00Z',\n"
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


VERIFIER_ORCHESTRATOR = (
    "GATE_VERSION = 'v@1'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log({'call': 'verify'})\n"
    "    return _V(component_id)\n"
)


LICENSE_SCANNER = (
    "def scan(component_id, repo_root):\n"
    "    _log({'call': 'license_scan'})\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)


SECRET_SCANNER = (
    "def scan(repo_root):\n"
    "    _log({'call': 'secret_scan'})\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    s = _S()\n"
    "    s['scope'] = 'precommit'\n"
    "    return s\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)


PROVENANCE_WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_provenance'})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'call': 'open_contradictions'})\n"
    "    return []\n"
)


MODULES = {
    ("provenance-checker", "provenance_checker"): PROVENANCE_CHECKER,
    ("spec-bundle-assembler", "spec_bundle_assembler"): SPEC_BUNDLE_ASSEMBLER,
    ("generation-loop", "generation_loop"): GENERATION_LOOP,
    ("provenance-tracker", "provenance_tracker"): PROVENANCE_TRACKER,
    ("verifier-orchestrator", "verifier_orchestrator"): VERIFIER_ORCHESTRATOR,
    ("license-scanner", "license_scanner"): LICENSE_SCANNER,
    ("secret-scanner", "secret_scanner"): SECRET_SCANNER,
    ("provenance-writer", "provenance_writer"): PROVENANCE_WRITER,
    ("spec-reviewer", "spec_reviewer"): SPEC_REVIEWER,
}


def build_repo(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("")

    header = "MODE = " + repr(mode) + "\n" + "LOG = " + repr(str(log)) + "\n"
    for (slug, module_name), body in MODULES.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module_name + ".py")).write_text(header + COMMON + body)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    acc = comp_dir / "acceptance"
    acc.mkdir()
    (acc / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )
    (acc / "AC-FOO-003.md").write_text(
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n"
    )

    t = repo_root / T
    t.mkdir(parents=True)
    for name in ("test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"):
        (t / name).write_text("x = 1\n")

    return repo_root, log


def read_log(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


EXPECTED_REMOVED = [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]


def test_miss_removes_unasked_tests_before_run_attempts(tmp_path):
    repo_root, log = build_repo(tmp_path, "miss")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED

    runs = [e for e in read_log(log) if e["call"] == "run_attempts"]
    assert len(runs) == 1
    assert runs[0]["exists_002"] is False
    assert runs[0]["exists_003"] is False

    t = repo_root / T
    assert not (t / "test_ac_foo_002.py").exists()
    assert not (t / "test_ac_foo_003.py").exists()
    assert (t / "test_ac_foo_001.py").exists()
    assert (t / "helper.py").exists()


def test_short_circuiting_hit_removes_unasked_tests(tmp_path):
    repo_root, log = build_repo(tmp_path, "hit")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == EXPECTED_REMOVED
    t = repo_root / T
    assert not (t / "test_ac_foo_002.py").exists()
    assert not (t / "test_ac_foo_003.py").exists()
    assert (t / "test_ac_foo_001.py").exists()
    assert (t / "helper.py").exists()


def test_sealed_component_removes_nothing(tmp_path):
    repo_root, log = build_repo(tmp_path, "sealed")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert list(field(result, "removed_tests")) == []
    t = repo_root / T
    for name in ("test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"):
        assert (t / name).exists(), name


def test_cli_prints_removed_lines(tmp_path, capsys):
    repo_root, log = build_repo(tmp_path, "miss")

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out

    assert code == 0
    lines = out.splitlines()
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines