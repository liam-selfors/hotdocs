# hotdocs-criterion: sha256:5d9a8f85889864083df3d73f25a384cc24b1dfd2f3dffaa641d0e407e3d077ad
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


_RECORD_HELPER = (
    "import json\n"
    "\n"
    "def _record(log, entry):\n"
    "    with open(log, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
    "\n"
)


def _assembler_source(log, raise_error):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "RAISE = " + repr(bool(raise_error)) + "\n"
        + "\n"
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "\n"
        + "_FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
        + "           'dependency_interfaces', 'dependency_context', 'dependency_usage', 'vars',\n"
        + "           'glossary', 'hint_code', 'spec_bundle_parts')\n"
        + "\n"
        + "class SpecBundle:\n"
        + "    def __init__(self, **kw):\n"
        + "        for name in _FIELDS:\n"
        + "            setattr(self, name, kw.get(name))\n"
        + "    def __getitem__(self, key):\n"
        + "        if key not in _FIELDS:\n"
        + "            raise KeyError(key)\n"
        + "        return getattr(self, key)\n"
        + "    def get(self, key, default=None):\n"
        + "        return getattr(self, key) if key in _FIELDS else default\n"
        + "    def keys(self):\n"
        + "        return list(_FIELDS)\n"
        + "    def __iter__(self):\n"
        + "        return iter(_FIELDS)\n"
        + "    def __len__(self):\n"
        + "        return len(_FIELDS)\n"
        + "    def __contains__(self, key):\n"
        + "        return key in _FIELDS\n"
        + "\n"
        + "class CriterionBundle:\n"
        + "    def __init__(self, **kw):\n"
        + "        self.__dict__.update(kw)\n"
        + "    def __getitem__(self, key):\n"
        + "        return self.__dict__[key]\n"
        + "    def get(self, key, default=None):\n"
        + "        return self.__dict__.get(key, default)\n"
        + "\n"
        + "def assemble(component_id, repo_root=None, mode='cold'):\n"
        + "    _record(LOG, {'component_id': component_id, 'repo_root': str(repo_root), 'mode': mode})\n"
        + "    if RAISE:\n"
        + "        raise ValueError('assemble failed: boom-9f3a')\n"
        + "    return SpecBundle(\n"
        + "        component_id=component_id,\n"
        + "        spec_bundle_hash='sha256:abc',\n"
        + "        spec='', interface='', constraints='',\n"
        + "        dependency_interfaces={}, dependency_context={}, dependency_usage={}, vars={},\n"
        + "        glossary='', hint_code=None,\n"
        + "        spec_bundle_parts={'spec': 'sha256:def', 'dependency_code': 'sha256:0123'},\n"
        + "    )\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root=None):\n"
        + "    return CriterionBundle(component_id=component_id, criterion_id=criterion_id,\n"
        + "                           covers='', criterion_text='', requirement_text='', interface='',\n"
        + "                           glossary='', dependency_interfaces={}, testing='', fixtures={})\n"
    )


def _compiler_source():
    return (
        "GATE_VERSION = 'cc@1'\n"
        "\n"
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id='', covers='', kind='', gherkin='', file=''):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "class InterfaceSurface:\n"
        "    def __init__(self, functions=None, types=None, module_name=''):\n"
        "        self.functions = functions or {}\n"
        "        self.types = types or {}\n"
        "        self.module_name = module_name\n"
        "\n"
        "class CompileReport:\n"
        "    def __init__(self, outputs, gate_version, summary):\n"
        "        self.outputs = outputs\n"
        "        self.gate_version = gate_version\n"
        "        self.summary = summary\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    return CompileReport([], GATE_VERSION, {'compiled': 0, 'errors': 0, 'skipped_non_compiled_kind': 0})\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    return {'status': 'error', 'message': 'line 1: stand-in'}\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _test_author_source():
    return (
        "GATE_VERSION = 'ta@1'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {'component_id': '', 'criterion_id': '', 'model': model, 'seed': seed,\n"
        "            'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        "            'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "            'repair_attempts': 0, 'probe_findings': []}\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _verifier_source():
    return (
        "GATE_VERSION = 'vo@1'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    raise RuntimeError('stand-in verify must not be called')\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def _license_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'ls@1'\n"
        + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _record(LOG, {'scanner': 'license', 'fn': 'scan', 'component_id': component_id})\n"
        + "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        + "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
        + "            'blocked': False, 'matches': [], 'notified': False,\n"
        + "            'notification_delivery_error': None, 'cache_hit': False}\n"
        + "\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )


def _secret_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        + "    pass\n"
        + "\n"
        + "def _result(scope):\n"
        + "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        + "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        + "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'ss@1'\n"
        + "\n"
        + "def scan(repo_root):\n"
        + "    _record(LOG, {'scanner': 'secret', 'fn': 'scan'})\n"
        + "    return _result('full')\n"
        + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _record(LOG, {'scanner': 'secret', 'fn': 'scan_files'})\n"
        + "    return _result('precommit')\n"
        + "\n"
        + "def propose(repo_root):\n"
        + "    _record(LOG, {'scanner': 'secret', 'fn': 'propose'})\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
        + "\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )


def _generator_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "GATE_VERSION = 'gen@3'\n"
        + "PROMPT_VERSION = 'v11'\n"
        + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _record(LOG, {'fn': 'generate'})\n"
        + "    return {'component_id': '', 'spec_bundle_hash': '', 'model': model,\n"
        + "            'prompt_version': PROMPT_VERSION, 'cache_hit': False, 'files': {},\n"
        + "            'model_call_error': None, 'refused': 'sealed-component',\n"
        + "            'retry_feedback': retry_feedback, 'mode': 'single', 'transcript_sha256': None,\n"
        + "            'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        + "\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _record(LOG, {'fn': 'commit_cache'})\n"
        + "\n"
        + "def check_write_allowed(bundle, repo_root=None):\n"
        + "    return None\n"
        + "\n"
        + "def render_prompt_sections(bundle, retry_feedback=None):\n"
        + "    return []\n"
        + "\n"
        + "def write_files(component_id, files, repo_root=None):\n"
        + "    _record(LOG, {'fn': 'write_files'})\n"
        + "\n"
        + "def check_assets(component_id, files, repo_root=None):\n"
        + "    return (None, [])\n"
        + "\n"
        + "def check_asset_environment(component_id, repo_root=None):\n"
        + "    return (None, [])\n"
    )


def _run_environment_source(python_adapter_sha):
    return (
        "PY_SHA = " + repr(python_adapter_sha) + "\n"
        + "PK = 'sha256:' + 'a' * 64\n"
        + "\n"
        + "class RunEnvironment:\n"
        + "    def __init__(self, ok, failure_message, interpreter, assets, drivers, plugin_dir):\n"
        + "        self.ok = ok\n"
        + "        self.failure_message = failure_message\n"
        + "        self.interpreter = interpreter\n"
        + "        self.assets = assets\n"
        + "        self.drivers = drivers\n"
        + "        self.plugin_dir = plugin_dir\n"
        + "    def __getitem__(self, key):\n"
        + "        return getattr(self, key)\n"
        + "    def get(self, key, default=None):\n"
        + "        return getattr(self, key, default)\n"
        + "    def pytest_args(self):\n"
        + "        return ['-p', 'hotdocs_run_plugins']\n"
        + "    def driver_fixtures(self):\n"
        + "        return []\n"
        + "    def env_for(self, code_dir):\n"
        + "        return {'HOTDOCS_ASSETS': '[]', 'HOTDOCS_DRIVERS': '[]'}\n"
        + "    def close(self):\n"
        + "        self.plugin_dir = None\n"
        + "    def to_dict(self):\n"
        + "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
        + "                'interpreter': self.interpreter, 'assets': self.assets,\n"
        + "                'drivers': self.drivers, 'plugin_dir': self.plugin_dir}\n"
        + "\n"
        + "def _env():\n"
        + "    return RunEnvironment(True, None, '/fake/python',\n"
        + "        [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        + "          'adapter_sha256': PY_SHA, 'versions': {'python': '3.12.4', 'packages': PK},\n"
        + "          'lockfile_sha256': None}],\n"
        + "        [], None)\n"
        + "\n"
        + "def prepare(component_id, repo_root):\n"
        + "    return _env()\n"
        + "\n"
        + "def prepare_capability(capability_id, repo_root):\n"
        + "    return _env()\n"
    )


_KIND_PYTHON_SOURCE = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': 'sha256:' + 'a' * 64},\n"
    "            'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
)

_COMPONENT_MD = (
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


def _build_repo(tmp_path, name, raise_in_assemble):
    repo_root = tmp_path / name / "repo"
    logs = tmp_path / name / "logs"
    logs.mkdir(parents=True)
    assemble_log = logs / "assemble.log"
    scan_log = logs / "scan.log"
    gen_log = logs / "generator.log"

    _write(repo_root / "specs" / "components" / "foo" / "component.md", _COMPONENT_MD)
    kind_python = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(kind_python, _KIND_PYTHON_SOURCE)
    py_sha = "sha256:" + hashlib.sha256(kind_python.read_bytes()).hexdigest()

    _write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
           _assembler_source(assemble_log, raise_in_assemble))
    _write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py", _compiler_source())
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source())
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", _verifier_source())
    _write(repo_root / "gen" / "license-scanner" / "license_scanner.py", _license_source(scan_log))
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", _secret_source(scan_log))
    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(gen_log))
    _write(repo_root / "gen" / "run-environment" / "run_environment.py", _run_environment_source(py_sha))

    return repo_root, assemble_log, scan_log


def test_current_provenance_key_reads_cold_bundle_and_gate_versions(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path, "ok", raise_in_assemble=False)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert field(key, "spec_bundle_hash") == "sha256:abc"

    calls = _read_log(assemble_log)
    assert calls, "assemble was never called"
    for call in calls:
        assert call["component_id"] == "comp-foo"
        assert call["mode"] == "cold"

    assert dict(field(key, "gate_versions")) == {
        "compiler": "cc@1",
        "generated_test": "ta@1",
        "verifier": "vo@1",
        "license_scanner": "ls@1",
        "secret_scanner": "ss@1",
        "generator": "gen@3+v11",
    }

    assert _read_log(scan_log) == []


def test_current_provenance_key_propagates_assemble_value_error(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path, "raises", raise_in_assemble=True)

    with pytest.raises(ValueError, match="boom-9f3a"):
        provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert _read_log(assemble_log), "assemble was never called"