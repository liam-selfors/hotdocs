# hotdocs-criterion: sha256:4df440a442f1666a10c9f27a6a8016da2ab9dd69607b05f109f972ae5d6438ad
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


PYTHON_ADAPTER = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
    + repr(PK)
    + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
)

FAKE_KIND_ADAPTER = (
    "KIND = 'fake'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'G.', 'test_author': 'T.'}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
)

FAKE_DRIVER = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "NAME = 'fake'\n"
    "FIXTURE = 'fake_session'\n"
    "\n"
    "def provision(repo_root):\n"
    "    data = json.loads((Path(repo_root) / 'fakedrv.json').read_text())\n"
    "    return {'ok': True, 'reason': '', 'versions': data['versions'], 'lockfile_sha256': None}\n"
)

ASSEMBLER = (
    "class SpecBundle:\n"
    "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
    "               'dependency_interfaces', 'dependency_context', 'dependency_usage', 'vars',\n"
    "               'glossary', 'hint_code', 'spec_bundle_parts')\n"
    "\n"
    "    def __init__(self, **kw):\n"
    "        for k in self._FIELDS:\n"
    "            setattr(self, k, kw.get(k))\n"
    "\n"
    "    def __getitem__(self, key):\n"
    "        if key not in self._FIELDS:\n"
    "            raise KeyError(key)\n"
    "        return getattr(self, key)\n"
    "\n"
    "    def get(self, key, default=None):\n"
    "        return getattr(self, key) if key in self._FIELDS else default\n"
    "\n"
    "    def keys(self):\n"
    "        return list(self._FIELDS)\n"
    "\n"
    "\n"
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    return SpecBundle(component_id=component_id, spec_bundle_hash='sha256:abc', spec='',\n"
    "                      interface='', constraints='', dependency_interfaces={},\n"
    "                      dependency_context={}, dependency_usage={}, vars={}, glossary='',\n"
    "                      hint_code=None,\n"
    "                      spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'})\n"
    "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    raise PreconditionFailure('not provided by stand-in')\n"
)

LICENSE = (
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
    "\n"
    "def scan(component_id, repo_root):\n"
    "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
    "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
    "            'blocked': False, 'matches': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
)

SECRET = (
    "def _result(scope):\n"
    "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
    "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
    "            'notification_delivery_error': None, 'cache_hit': False}\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "def scan(repo_root):\n"
    "    return _result('full')\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    return _result('precommit')\n"
)


def build(tmp_path, with_drivers_field=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind fake\n\nA fixed definition text for the fake kind.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_KIND_ADAPTER)
    write(repo_root / "gen" / "driver-fake" / "driver_fake.py", FAKE_DRIVER)
    write(repo_root / "fakedrv.json", json.dumps({"versions": {"fakedrv": "2.0"}}))
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "assets: [fake:static/a.fake]\n"
        "drivers: [fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )

    # Dependency stand-ins for current_provenance_key.
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER)
    write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
          "GATE_VERSION = 'cc@1'\n")
    write(repo_root / "gen" / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
          "GATE_VERSION = 'vo@1'\n")
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", LICENSE)
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", SECRET)
    write(repo_root / "gen" / "generator" / "generator.py",
          "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n")

    pa = sha(repo_root / "gen" / "kind-python" / "kind_python.py")
    d = sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    da = sha(repo_root / "gen" / "driver-fake" / "driver_fake.py")

    p_entry = {"kind": "python", "path": ".", "definition_sha256": None, "adapter_sha256": pa,
               "versions": {"python": "3.12.4", "packages": PK}, "lockfile_sha256": None}
    fake_entry = {"kind": "fake", "path": "static/a.fake", "definition_sha256": d,
                  "adapter_sha256": a, "versions": {"fakec": "2.0.0"}, "lockfile_sha256": None}
    e = [p_entry, fake_entry]
    dr = {"name": "fake", "definition_sha256": None, "adapter_sha256": da,
          "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}

    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": e,
    }
    if with_drivers_field:
        manifest["drivers"] = [dr]
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))
    return repo_root, e, dr


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo_root, _, _ = build(tmp_path)
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.1"}}))

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo_root, _, _ = build(tmp_path)
    driver = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    driver.write_text(driver.read_text() + "# a comment line\n")

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_field_is_drivers_differ(tmp_path):
    repo_root, _, _ = build(tmp_path, with_drivers_field=False)

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_drivers_and_hit(tmp_path):
    repo_root, _, dr = build(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)
    assert list(field(key, "drivers")) == [dr]

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None