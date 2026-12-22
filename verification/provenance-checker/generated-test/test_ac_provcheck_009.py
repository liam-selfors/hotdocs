# hotdocs-criterion: sha256:91f6a7a1244bad27273c904adf88b1677b74c2104e5c57a098b1042ec43d0ad5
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
        "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
        "               'dependency_interfaces', 'dependency_context', 'dependency_usage',\n"
        "               'vars', 'glossary', 'hint_code', 'spec_bundle_parts')\n"
        "\n"
        "    def __init__(self, **kwargs):\n"
        "        for name in self._FIELDS:\n"
        "            setattr(self, name, kwargs[name])\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        if key not in self._FIELDS:\n"
        "            raise KeyError(key)\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        if key in self._FIELDS:\n"
        "            return getattr(self, key)\n"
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
        "    def __contains__(self, key):\n"
        "        return key in self._FIELDS\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(ASSEMBLE_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'repo_root': str(repo_root), 'mode': mode}) + '\\n')\n"
    )
    if raise_error:
        src += "    raise ValueError(" + repr("assemble-stand-in-failure-7f3a") + ")\n"
    else:
        src += (
            "    return SpecBundle(\n"
            "        component_id=component_id,\n"
            "        spec_bundle_hash='sha256:abc',\n"
            "        spec='spec text',\n"
            "        interface='interface text',\n"
            "        constraints='',\n"
            "        dependency_interfaces={},\n"
            "        dependency_context={},\n"
            "        dependency_usage={},\n"
            "        vars={},\n"
            "        glossary='',\n"
            "        hint_code=None,\n"
            "        spec_bundle_parts={'spec': 'sha256:s1', 'dependency_code': 'sha256:d1'},\n"
            "    )\n"
        )
    src += (
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise PreconditionFailure('not used')\n"
    )
    return src


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    assemble_log = logs / "assemble.log"
    scan_log = logs / "scan.log"
    prov_log = logs / "provision.log"

    # Component frontmatter (no assets, not sealed).
    _write(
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

    # Fake python adapter.
    pk = "sha256:" + "a" * 64
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "KIND = 'python'\n"
        "PROV_LOG = " + repr(str(prov_log)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(PROV_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('python\\n')\n"
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': " + repr(pk) + "},\n"
        "            'lockfile_sha256': None, 'interpreter': '/fake/python'}\n",
    )

    # spec-bundle-assembler stand-in.
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _assembler_source(assemble_log, raise_error=False),
    )

    # criterion-compiler (sealed, under pipeline/).
    _write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "GATE_VERSION = " + repr("cc@1") + "\n",
    )

    # test-author.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = " + repr("ta@1") + "\n",
    )

    # verifier-orchestrator.
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = " + repr("vo@1") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n",
    )

    # license-scanner.
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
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
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n",
    )

    # secret-scanner.
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('secret_scanner.scan\\n')\n"
        "    return _result('full')\n"
        "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('secret_scanner.scan_files\\n')\n"
        "    return _result('precommit')\n",
    )

    # generator.
    _write(
        repo_root / "gen" / "generator" / "generator.py",
        "GATE_VERSION = " + repr("gen@3") + "\n"
        "PROMPT_VERSION = " + repr("v11") + "\n",
    )

    # run-environment stand-in: returns a full RunEnvironment shape.
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "b" * 64,
        "versions": {"python": "3.12.4", "packages": pk},
        "lockfile_sha256": None,
    }
    _write(
        repo_root / "gen" / "run-environment" / "run_environment.py",
        "import copy\n"
        "\n"
        "PYTHON_ENTRY = " + repr(python_entry) + "\n"
        "\n"
        "\n"
        "class RunEnvironment:\n"
        "    def __init__(self, ok, failure_message, interpreter, assets, drivers, plugin_dir):\n"
        "        self.ok = ok\n"
        "        self.failure_message = failure_message\n"
        "        self.interpreter = interpreter\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "        self.plugin_dir = plugin_dir\n"
        "\n"
        "    def pytest_args(self):\n"
        "        return ['-p', 'hotdocs_run_plugins']\n"
        "\n"
        "    def driver_fixtures(self):\n"
        "        return []\n"
        "\n"
        "    def env_for(self, code_dir):\n"
        "        return {'HOTDOCS_ASSETS': '[]', 'HOTDOCS_DRIVERS': '[]'}\n"
        "\n"
        "    def close(self):\n"
        "        self.plugin_dir = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'failure_message': self.failure_message,\n"
        "                'interpreter': self.interpreter, 'assets': copy.deepcopy(self.assets),\n"
        "                'drivers': copy.deepcopy(self.drivers), 'plugin_dir': self.plugin_dir}\n"
        "\n"
        "\n"
        "def prepare(component_id, repo_root):\n"
        "    return RunEnvironment(True, None, '/fake/python', [copy.deepcopy(PYTHON_ENTRY)], [], None)\n"
        "\n"
        "\n"
        "def prepare_capability(capability_id, repo_root):\n"
        "    return RunEnvironment(True, None, '/fake/python', [copy.deepcopy(PYTHON_ENTRY)], [], None)\n",
    )

    return repo_root, assemble_log, scan_log


def _read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_current_provenance_key_reads_bundle_and_gate_versions_without_scanning(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert field(key, "spec_bundle_hash") == "sha256:abc"

    calls = [json.loads(line) for line in _read_lines(assemble_log)]
    assert len(calls) >= 1
    assert any(c["component_id"] == "comp-foo" and c["mode"] == "cold" for c in calls), calls
    for c in calls:
        assert c["component_id"] == "comp-foo"
        assert c["mode"] == "cold"

    gate_versions = field(key, "gate_versions")
    assert dict(gate_versions) == {
        "compiler": "cc@1",
        "generated_test": "ta@1",
        "verifier": "vo@1",
        "license_scanner": "ls@1",
        "secret_scanner": "ss@1",
        "generator": "gen@3+v11",
    }

    assert _read_lines(scan_log) == []


def test_current_provenance_key_propagates_assemble_value_error(tmp_path):
    repo_root, assemble_log, scan_log = _build_repo(tmp_path)
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _assembler_source(assemble_log, raise_error=True),
    )

    with pytest.raises(ValueError, match="assemble-stand-in-failure-7f3a"):
        provenance_checker.current_provenance_key("comp-foo", repo_root)

    assert _read_lines(scan_log) == []