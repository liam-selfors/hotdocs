# hotdocs-criterion: sha256:a1e3935e512503827052baa1101173137ad9096084eb9fe1397f412f4927d0ee
import json
from pathlib import Path

import component_gate_runner


T = "verification/foo/generated-test/"
TEST_NAMES = ["test_ac_foo_001.py", "test_ac_foo_002.py", "test_ac_foo_003.py", "helper.py"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _common(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "def _report():\n"
        "    return {'component_id': 'comp-foo', 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': None, 'mutation_error': None, 'mutation_threshold': None,\n"
        "            'mutation_mutants': None, 'mutation_killed': None, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'overall': 'pass'}\n"
        "def _license():\n"
        "    return {'component_id': 'comp-foo', 'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def _secret():\n"
        "    return {'scope': 'full', 'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "            'flagged': False, 'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def _gen():\n"
        "    return {'component_id': 'comp-foo', 'spec_bundle_hash': 'sha256:abc', 'model': 'm',\n"
        "            'prompt_version': 'v1', 'cache_hit': False, 'files': {'foo.py': 'x = 1'},\n"
        "            'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "            'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "            'isolation': None}\n"
    )


def _checker(mode):
    return (
        "MODE = " + repr(mode) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:a', 'dependency_code': 'sha256:b'}\n"
        "        self.gate_versions = {'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0', 'generator': 'generator@3.0.0+v11'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "class _SealedKey:\n"
        "    def __init__(self):\n"
        "        self.owners = ['pipeline-team']\n"
        "        self.source_path = 'legacy/foo/'\n"
        "        self.source_hash = 'sha256:' + '0' * 64\n"
        "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key'})\n"
        "    return _SealedKey() if MODE == 'sealed' else None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key'})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance'})\n"
        "    if MODE == 'hit':\n"
        "        return {'hit': True, 'reason': None, 'verification_report': _report(),\n"
        "                'license_scan': _license(), 'secret_scan': _secret(),\n"
        "                'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': True, 'reason': 'no_manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    )


ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'call': 'assemble'})\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
    "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:a', 'dependency_code': 'sha256:b'}}\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
)

LOOP = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "    'missing_asset', 'malformed_layout')\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    t = Path(repo_root) / 'verification' / 'foo' / 'generated-test'\n"
    "    _log({'call': 'run_attempts',\n"
    "          'exists_002': (t / 'test_ac_foo_002.py').exists(),\n"
    "          'exists_003': (t / 'test_ac_foo_003.py').exists()})\n"
    "    return {'passed': True, 'stop_reason': 'passed',\n"
    "            'attempts': [{'number': 1, 'outcome': 'passed'}],\n"
    "            'generation_result': _gen(), 'verification_report': _report(),\n"
    "            'surface_report': {'ok': True, 'findings': []}}\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'call': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
)

TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'call': 'write_attempt_record'})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'verify'})\n"
    "    return _report()\n"
)

LICENSE = (
    "def scan(component_id, repo_root):\n"
    "    _log({'call': 'license_scan'})\n"
    "    return _license()\n"
    "def gate_version(repo_root):\n"
    "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
)

SECRET = (
    "def scan(repo_root):\n"
    "    _log({'call': 'secret_scan'})\n"
    "    return _secret()\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return _secret()\n"
    "def gate_version(repo_root):\n"
    "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_provenance'})\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'call': 'write_sealed_provenance'})\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'call': 'open_contradictions'})\n"
    "    return []\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
    "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build(repo_root, mode):
    log = repo_root.parent / (repo_root.name + "-calls.log")
    common = _common(log)
    fakes = {
        "provenance-checker": _checker(mode),
        "spec-bundle-assembler": ASSEMBLER,
        "generation-loop": LOOP,
        "provenance-tracker": TRACKER,
        "verifier-orchestrator": VERIFIER,
        "license-scanner": LICENSE,
        "secret-scanner": SECRET,
        "provenance-writer": WRITER,
        "spec-reviewer": REVIEWER,
    }
    for slug, body in fakes.items():
        _write(repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"), common + body)

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n"
        "# Foo\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-003.md",
        "# AC-FOO-003\n\nCovers: R-FOO-003\nKind: compiled\n",
    )
    for name in TEST_NAMES:
        _write(repo_root / T / name, "x = 1")
    return log


def read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def exists(repo_root, name):
    return (repo_root / T / name).exists()


def test_miss_removes_unasked_tests_before_run_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = build(repo_root, "miss")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "removed_tests") == [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]
    entries = [e for e in read_log(log) if e["call"] == "run_attempts"]
    assert len(entries) == 1
    assert entries[0]["exists_002"] is False
    assert entries[0]["exists_003"] is False
    assert exists(repo_root, "test_ac_foo_001.py")
    assert exists(repo_root, "helper.py")
    assert not exists(repo_root, "test_ac_foo_002.py")
    assert not exists(repo_root, "test_ac_foo_003.py")


def test_short_circuiting_hit_removes_unasked_tests(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root, "hit")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "removed_tests") == [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"]
    assert not exists(repo_root, "test_ac_foo_002.py")
    assert not exists(repo_root, "test_ac_foo_003.py")
    assert exists(repo_root, "test_ac_foo_001.py")
    assert exists(repo_root, "helper.py")


def test_sealed_component_removes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root, "sealed")

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    assert field(result, "removed_tests") == []
    for name in TEST_NAMES:
        assert exists(repo_root, name), name


def test_cli_prints_removed_lines(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root, "miss")

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    lines = [line.rstrip() for line in out.splitlines()]

    assert code == 0
    assert "removed " + T + "test_ac_foo_002.py" in lines
    assert "removed " + T + "test_ac_foo_003.py" in lines