# hotdocs-criterion: sha256:529369e0792a43607574b1e6732eba7ea3ba419906c7863c447f964dcd6f235d
"""AC-PROVCHECK-009: current_provenance_key reads the cold bundle and gate
versions from its dependencies, runs no scan, and lets an exception from
assemble propagate unchanged."""

import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


SPEC_PART = "sha256:" + "1" * 64
DEP_PART = "sha256:" + "2" * 64


def _assembler_source(log_path, raise_error):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RAISE = " + repr(bool(raise_error)) + "\n"
        "SPEC_PART = " + repr(SPEC_PART) + "\n"
        "DEP_PART = " + repr(DEP_PART) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "_FIELDS = ['component_id', 'spec_bundle_hash', 'spec', 'interface',\n"
        "           'constraints', 'dependency_interfaces', 'dependency_context',\n"
        "           'dependency_usage', 'vars', 'glossary', 'hint_code',\n"
        "           'spec_bundle_parts']\n"
        "\n"
        "class SpecBundle:\n"
        "    def __init__(self, component_id):\n"
        "        self.component_id = component_id\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec = ''\n"
        "        self.interface = ''\n"
        "        self.constraints = ''\n"
        "        self.dependency_interfaces = {}\n"
        "        self.dependency_context = {}\n"
        "        self.dependency_usage = {}\n"
        "        self.vars = {}\n"
        "        self.glossary = ''\n"
        "        self.hint_code = None\n"
        "        self.spec_bundle_parts = {'spec': SPEC_PART, 'dependency_code': DEP_PART}\n"
        "    def __getitem__(self, key):\n"
        "        if key not in _FIELDS:\n"
        "            raise KeyError(key)\n"
        "        return getattr(self, key)\n"
        "    def get(self, key, default=None):\n"
        "        if key not in _FIELDS:\n"
        "            return default\n"
        "        return getattr(self, key)\n"
        "    def keys(self):\n"
        "        return list(_FIELDS)\n"
        "    def __iter__(self):\n"
        "        return iter(_FIELDS)\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'mode': mode,\n"
        "                            'repo_root': str(repo_root)}) + '\\n')\n"
        "    if RAISE:\n"
        "        raise ValueError('assemble-sentinel-failure')\n"
        "    return SpecBundle(component_id)\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise PreconditionFailure('not used by this test')\n"
    )


def _compiler_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'cc@1'\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + '\\n')\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _log('compile')\n"
        "    raise RuntimeError('compile must not be called')\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    _log('compile_criterion')\n"
        "    return {'status': 'error', 'message': 'line 1: not used'}\n"
    )


def _test_author_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'ta@1'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('author_test\\n')\n"
        "    raise RuntimeError('author_test must not be called')\n"
    )


def _verifier_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'vo@1'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('verify\\n')\n"
        "    raise RuntimeError('verify must not be called')\n"
    )


def _license_source(scan_log):
    return (
        "LOG = " + repr(str(scan_log)) + "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "def scan(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('license_scanner.scan\\n')\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
    )


def _secret_source(scan_log):
    return (
        "LOG = " + repr(str(scan_log)) + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'digests': [],\n"
        "            'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + '\\n')\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan')\n"
        "    return _result('full')\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scanner.scan_files')\n"
        "    return _result('precommit')\n"
        "def propose(repo_root):\n"
        "    _log('secret_scanner.propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _generator_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'gen@3'\n"
        "PROMPT_VERSION = 'v11'\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + '\\n')\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate')\n"
        "    raise RuntimeError('generate must not be called')\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    _log('write_files')\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


KIND_PYTHON_SOURCE = (
    "KIND = 'python'\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4',\n"
    "            'packages': 'sha256:' + 'a' * 64}, 'lockfile_sha256': None,\n"
    "            'interpreter': '/fake/python'}\n"
)

COMPONENT_MD = (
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


def _plant(tmp_path, raise_error):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    assemble_log = logs / "assemble.log"
    scan_log = logs / "scan.log"
    other_log = logs / "other.log"

    _write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
           _assembler_source(assemble_log, raise_error))
    _write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
           _compiler_source(other_log))
    _write(repo_root / "gen" / "test-author" / "test_author.py",
           _test_author_source(other_log))
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
           _verifier_source(other_log))
    _write(repo_root / "gen" / "license-scanner" / "license_scanner.py",
           _license_source(scan_log))
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
           _secret_source(scan_log))
    _write(repo_root / "gen" / "generator" / "generator.py",
           _generator_source(other_log))
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    _write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)
    return repo_root, assemble_log, scan_log, other_log


def _read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_current_provenance_key_reads_bundle_and_gate_versions_without_scanning(tmp_path):
    repo_root, assemble_log, scan_log, other_log = _plant(tmp_path, raise_error=False)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert field(key, "spec_bundle_hash") == "sha256:abc"
    assert dict(field(key, "spec_bundle_parts")) == {
        "spec": SPEC_PART,
        "dependency_code": DEP_PART,
    }

    calls = [json.loads(line) for line in _read_lines(assemble_log)]
    assert calls, "assemble was never called"
    assert any(c["component_id"] == "comp-foo" and c["mode"] == "cold" for c in calls), calls
    for c in calls:
        assert c["component_id"] == "comp-foo"
        assert c["mode"] == "cold"

    assert dict(field(key, "gate_versions")) == {
        "compiler": "cc@1",
        "generated_test": "ta@1",
        "verifier": "vo@1",
        "license_scanner": "ls@1",
        "secret_scanner": "ss@1",
        "generator": "gen@3+v11",
    }

    assert _read_lines(scan_log) == [], "a scanner's scan was called"
    assert _read_lines(other_log) == [], "generation, compilation or verification was run"


def test_current_provenance_key_propagates_assemble_value_error(tmp_path):
    repo_root, assemble_log, scan_log, other_log = _plant(tmp_path, raise_error=True)

    with pytest.raises(ValueError) as excinfo:
        provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert type(excinfo.value) is ValueError
    assert str(excinfo.value) == "assemble-sentinel-failure"
    assert _read_lines(assemble_log), "assemble was never called"
    assert _read_lines(scan_log) == []