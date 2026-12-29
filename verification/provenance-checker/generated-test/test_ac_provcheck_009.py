# hotdocs-criterion: sha256:1ea313b3189133720781d5027c5b0e8556e8b52751278ff283720a18510ecfeb
"""AC-PROVCHECK-009: current_provenance_key reads the cold-mode bundle and
the gates' versions, runs no scan, and lets an exception from assemble
propagate unchanged (R-PROVCHECK-005)."""

import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _assembler_source(assemble_log, raise_error):
    src = (
        "import json\n"
        "\n"
        "ASSEMBLE_LOG = " + repr(str(assemble_log)) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class SpecBundle:\n"
        "    _FIELDS = (\n"
        "        'component_id', 'spec_bundle_hash', 'spec', 'interface',\n"
        "        'constraints', 'dependency_interfaces', 'dependency_context',\n"
        "        'dependency_usage', 'vars', 'glossary', 'hint_code',\n"
        "        'spec_bundle_parts', 'indirect_code', 'testing_hash',\n"
        "    )\n"
        "\n"
        "    def __init__(self, **kwargs):\n"
        "        for name in self._FIELDS:\n"
        "            setattr(self, name, kwargs[name])\n"
        "\n"
        "    def __getitem__(self, name):\n"
        "        if name not in self._FIELDS:\n"
        "            raise KeyError(name)\n"
        "        return getattr(self, name)\n"
        "\n"
        "    def get(self, name, default=None):\n"
        "        if name in self._FIELDS:\n"
        "            return getattr(self, name)\n"
        "        return default\n"
        "\n"
        "    def keys(self):\n"
        "        return list(self._FIELDS)\n"
        "\n"
        "    def __iter__(self):\n"
        "        return iter(self._FIELDS)\n"
        "\n"
        "    def __len__(self):\n"
        "        return len(self._FIELDS)\n"
        "\n"
        "\n"
        "class CriterionBundle(SpecBundle):\n"
        "    _FIELDS = (\n"
        "        'component_id', 'criterion_id', 'covers', 'criterion_text',\n"
        "        'requirement_text', 'interface', 'glossary',\n"
        "        'dependency_interfaces', 'testing', 'fixtures',\n"
        "    )\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(ASSEMBLE_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id,\n"
        "                             'repo_root': str(repo_root),\n"
        "                             'mode': mode}) + '\\n')\n"
    )
    if raise_error:
        src += "    raise ValueError('stand-in assemble refused comp-foo')\n"
    else:
        src += (
            "    return SpecBundle(\n"
            "        component_id=component_id,\n"
            "        spec_bundle_hash='sha256:abc',\n"
            "        spec='', interface='', constraints='',\n"
            "        dependency_interfaces={}, dependency_context={},\n"
            "        dependency_usage={}, vars={}, glossary='',\n"
            "        hint_code=None,\n"
            "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
            "        indirect_code={},\n"
            "        testing_hash='sha256:e',\n"
            "    )\n"
        )
    src += (
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return CriterionBundle(\n"
        "        component_id=component_id, criterion_id=criterion_id,\n"
        "        covers='', criterion_text='', requirement_text='',\n"
        "        interface='', glossary='', dependency_interfaces={},\n"
        "        testing='', fixtures={},\n"
        "    )\n"
        "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    return {}\n"
    )
    return src


def _criterion_compiler_source():
    return (
        "GATE_VERSION = " + repr("cc@1") + "\n"
        "\n"
        "\n"
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id='', covers='', kind='', gherkin='', file=''):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "class InterfaceSurface:\n"
        "    def __init__(self, functions=None, types=None, module_name=''):\n"
        "        self.functions = functions if functions is not None else {}\n"
        "        self.types = types if types is not None else {}\n"
        "        self.module_name = module_name\n"
        "\n"
        "\n"
        "class CompileReport:\n"
        "    def __init__(self, outputs, gate_version, summary):\n"
        "        self.outputs = outputs\n"
        "        self.gate_version = gate_version\n"
        "        self.summary = summary\n"
        "\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    return CompileReport([], GATE_VERSION,\n"
        "                         {'compiled': 0, 'errors': 0, 'skipped_non_compiled_kind': 0})\n"
        "\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    return {'status': 'error', 'message': 'line 1: stand-in'}\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _test_author_source():
    return (
        "GATE_VERSION = " + repr("ta@1") + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model, 'seed': seed, 'prompt_version': 'v1',\n"
        "        'cache_hit': False, 'file': None,\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "        'repair_attempts': 0, 'probe_findings': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _verifier_source():
    return (
        "GATE_VERSION = " + repr("vo@1") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "class VerificationReport:\n"
        "    def __init__(self, component_id):\n"
        "        self.component_id = component_id\n"
        "        self.criteria = []\n"
        "        self.requirement_results = {}\n"
        "        self.interface_drift = False\n"
        "        self.interface_drift_findings = []\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.mutation_threshold = 0.8\n"
        "        self.mutation_mutants = 10\n"
        "        self.mutation_killed = 10\n"
        "        self.mutation_survivors = []\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.containment = 'contained by the caller'\n"
        "        self.overall = 'pass'\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dict(self.__dict__)\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    raise AssertionError('verify must not be called')\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _license_scanner_source(scan_log):
    return (
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ls@1") + "\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('license_scanner.scan\\n')\n"
        "    return {\n"
        "        'component_id': component_id, 'gate_version': 'ls@1',\n"
        "        'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None, 'block_threshold': None,\n"
        "        'blocked': False, 'matches': [], 'notified': False,\n"
        "        'notification_delivery_error': None, 'cache_hit': False,\n"
        "    }\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _secret_scanner_source(scan_log):
    return (
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class SecretScanResult:\n"
        "    def __init__(self, scope):\n"
        "        self.scope = scope\n"
        "        self.gate_version = 'ss@1'\n"
        "        self.flagged = False\n"
        "        self.matches = []\n"
        "        self.allowed = []\n"
        "        self.digests = []\n"
        "        self.unused_allowlist_entries = []\n"
        "        self.notified = False\n"
        "        self.notification_delivery_error = None\n"
        "        self.cache_hit = False\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dict(self.__dict__)\n"
        "\n"
        "\n"
        "def _record(name):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(name + '\\n')\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _record('secret_scanner.scan')\n"
        "    return SecretScanResult('full')\n"
        "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _record('secret_scanner.scan_files')\n"
        "    return SecretScanResult('precommit')\n"
        "\n"
        "\n"
        "def propose(repo_root):\n"
        "    _record('secret_scanner.propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _generator_source():
    return (
        "GATE_VERSION = " + repr("gen@3") + "\n"
        "PROMPT_VERSION = " + repr("v11") + "\n"
        "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    raise AssertionError('generate must not be called')\n"
        "\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    raise AssertionError('commit_cache must not be called')\n"
        "\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    raise AssertionError('write_files must not be called')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


def _kind_python_source():
    pk = "sha256:" + "a" * 64
    return (
        "KIND = 'python'\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '',\n"
        "            'versions': {'python': '3.12.4', 'packages': " + repr(pk) + "},\n"
        "            'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def _component_md():
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )


def _build_repo(tmp_path, raise_error=False):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    assemble_log = logs / "assemble.log"
    scan_log = logs / "scan.log"

    _write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
           _assembler_source(assemble_log, raise_error))
    _write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
           _criterion_compiler_source())
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source())
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
           _verifier_source())
    _write(repo_root / "gen" / "license-scanner" / "license_scanner.py",
           _license_scanner_source(scan_log))
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
           _secret_scanner_source(scan_log))
    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source())
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _kind_python_source())
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md())
    return repo_root, assemble_log, scan_log


def _read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_current_provenance_key_reads_bundle_and_gate_versions(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert field(key, "spec_bundle_hash") == "sha256:abc"

    calls = [json.loads(line) for line in _read_lines(assemble_log)]
    assert calls, "assemble was never called"
    assert all(c["component_id"] == "comp-foo" for c in calls)
    assert all(c["mode"] == "cold" for c in calls)

    gate_versions = field(key, "gate_versions")
    assert dict(gate_versions) == {
        "compiler": "cc@1",
        "generated_test": "ta@1",
        "verifier": "vo@1",
        "license_scanner": "ls@1",
        "secret_scanner": "ss@1",
        "generator": "gen@3+v11",
    }

    assert _read_lines(scan_log) == [], "a scanner's scan was called"


def test_current_provenance_key_propagates_assemble_value_error(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path, raise_error=True)

    with pytest.raises(ValueError) as excinfo:
        provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert type(excinfo.value) is ValueError
    assert str(excinfo.value) == "stand-in assemble refused comp-foo"
    assert _read_lines(assemble_log), "assemble was never called"
    assert _read_lines(scan_log) == []