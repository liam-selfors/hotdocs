# hotdocs-criterion: sha256:2e569ceb484acebe23d5265cbbdeda501a66bd3b5c2d052becd940b9d007188b
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def read_log(path):
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


def assembler_source(log_path, raise_error):
    src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RAISE = " + repr(bool(raise_error)) + "\n"
        "\n"
        "class SpecBundle:\n"
        "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
        "               'dependency_interfaces', 'dependency_context', 'dependency_usage',\n"
        "               'vars', 'glossary', 'hint_code', 'spec_bundle_parts')\n"
        "    def __init__(self, **kw):\n"
        "        for k in self._FIELDS:\n"
        "            setattr(self, k, kw.get(k))\n"
        "    def __getitem__(self, key):\n"
        "        if key not in self._FIELDS:\n"
        "            raise KeyError(key)\n"
        "        return getattr(self, key)\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key) if key in self._FIELDS else default\n"
        "    def keys(self):\n"
        "        return list(self._FIELDS)\n"
        "    def __iter__(self):\n"
        "        return iter(self._FIELDS)\n"
        "    def __len__(self):\n"
        "        return len(self._FIELDS)\n"
        "\n"
        "class CriterionBundle(SpecBundle):\n"
        "    _FIELDS = ('component_id', 'criterion_id', 'covers', 'criterion_text',\n"
        "               'requirement_text', 'interface', 'glossary',\n"
        "               'dependency_interfaces', 'testing')\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'mode': mode,\n"
        "                             'repo_root': str(repo_root)}) + '\\n')\n"
        "    if RAISE:\n"
        "        raise ValueError('assemble-boom-sentinel')\n"
        "    return SpecBundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec='', interface='', constraints='',\n"
        "        dependency_interfaces={}, dependency_context={}, dependency_usage={},\n"
        "        vars={}, glossary='', hint_code=None,\n"
        "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root=None):\n"
        "    return CriterionBundle(component_id=component_id, criterion_id=criterion_id,\n"
        "                           covers='', criterion_text='', requirement_text='',\n"
        "                           interface='', glossary='', dependency_interfaces={},\n"
        "                           testing='')\n"
    )
    return src


def license_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('scan ' + str(component_id) + '\\n')\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None,\n"
        "            'block_threshold': None, 'blocked': False, 'matches': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def secret_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'unused_allowlist_entries': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('scan\\n')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('scan_files\\n')\n"
        "    return _result('precommit')\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def compiler_source():
    return (
        "GATE_VERSION = 'cc@1'\n"
        "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    raise AssertionError('compile must not be called')\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    return {'status': 'error', 'message': 'line 1: stand-in'}\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def test_author_source():
    return (
        "GATE_VERSION = 'ta@1'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    raise AssertionError('author_test must not be called')\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def verifier_source():
    return (
        "GATE_VERSION = 'vo@1'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    raise AssertionError('verify must not be called')\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def generator_source():
    return (
        "GATE_VERSION = 'gen@3'\n"
        "PROMPT_VERSION = 'v11'\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    raise AssertionError('generate must not be called')\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    raise AssertionError('commit_cache must not be called')\n"
    )


def kind_python_source():
    return (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '',\n"
        "            'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "},\n"
        "            'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
    )


def run_environment_source():
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "b" * 64,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    return (
        "PY_ENTRY = " + repr(python_entry) + "\n"
        "\n"
        "class RunEnvironment:\n"
        "    def __init__(self, ok, failure_message, interpreter, assets, drivers, plugin_dir):\n"
        "        self.ok = ok\n"
        "        self.failure_message = failure_message\n"
        "        self.interpreter = interpreter\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "        self.plugin_dir = plugin_dir\n"
        "    def pytest_args(self):\n"
        "        return ['-p', 'hotdocs_run_plugins']\n"
        "    def driver_fixtures(self):\n"
        "        return []\n"
        "    def env_for(self, code_dir):\n"
        "        return {'HOTDOCS_ASSETS': '[]', 'HOTDOCS_DRIVERS': '[]'}\n"
        "    def close(self):\n"
        "        self.plugin_dir = None\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
        "                'interpreter': self.interpreter, 'assets': list(self.assets),\n"
        "                'drivers': list(self.drivers), 'plugin_dir': self.plugin_dir}\n"
        "\n"
        "def prepare(component_id, repo_root):\n"
        "    return RunEnvironment(True, None, '/fake/python', [dict(PY_ENTRY)], [], None)\n"
        "\n"
        "def prepare_capability(capability_id, repo_root):\n"
        "    return RunEnvironment(True, None, '/fake/python', [], [], None)\n"
    )


def build_repo(tmp_path, raise_error=False):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    assemble_log = logs / "assemble.log"
    license_log = logs / "license_scan.log"
    secret_log = logs / "secret_scan.log"

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", kind_python_source())
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(assemble_log, raise_error),
    )
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        compiler_source(),
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", test_author_source())
    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        verifier_source(),
    )
    write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        license_source(license_log),
    )
    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        secret_source(secret_log),
    )
    write(repo_root / "gen" / "generator" / "generator.py", generator_source())
    write(
        repo_root / "gen" / "run-environment" / "run_environment.py",
        run_environment_source(),
    )
    return repo_root, assemble_log, license_log, secret_log


def test_current_provenance_key_reads_stand_ins(tmp_path):
    repo_root, assemble_log, license_log, secret_log = build_repo(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert field(key, "spec_bundle_hash") == "sha256:abc"

    calls = [json.loads(line) for line in read_log(assemble_log)]
    assert len(calls) >= 1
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

    assert read_log(license_log) == []
    assert read_log(secret_log) == []


def test_current_provenance_key_propagates_assemble_value_error(tmp_path):
    repo_root, assemble_log, license_log, secret_log = build_repo(
        tmp_path, raise_error=True
    )

    with pytest.raises(ValueError, match="assemble-boom-sentinel"):
        provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert len(read_log(assemble_log)) >= 1