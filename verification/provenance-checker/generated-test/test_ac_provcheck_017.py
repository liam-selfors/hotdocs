# hotdocs-criterion: sha256:8dad70e5d9acd9a710d7e4d32487b2b0fcac37ffd4a0745b97a409e307db2ed9
"""AC-PROVCHECK-017: a changed driver's versions or adapter is `environment differs`;
a manifest with no drivers field is `drivers differ`; an unchanged one hits."""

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
    path.write_text(text, encoding="utf-8")


def kind_python_source():
    return "\n".join([
        "KIND = 'python'",
        "",
        "",
        "def guidance():",
        "    return {'generator': '', 'test_author': ''}",
        "",
        "",
        "def provision(repo_root):",
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "},",
        "            'lockfile_sha256': None, 'interpreter': '/fake/python'}",
        "",
    ])


def kind_fake_source():
    return "\n".join([
        "KIND = 'fake'",
        "",
        "",
        "def guidance():",
        "    return {'generator': 'G.', 'test_author': 'T.'}",
        "",
        "",
        "def provision(repo_root):",
        "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}",
        "",
    ])


def driver_fake_source(config_path):
    return "\n".join([
        "import json",
        "",
        "NAME = 'fake'",
        "FIXTURE = 'fake_session'",
        "_CONFIG = " + repr(str(config_path)),
        "",
        "",
        "def provision(repo_root):",
        "    with open(_CONFIG, encoding='utf-8') as handle:",
        "        data = json.load(handle)",
        "    return {'ok': True, 'reason': '', 'versions': data['versions'], 'lockfile_sha256': None}",
        "",
    ])


def assembler_source(log_path):
    return "\n".join([
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "class PreconditionFailure(Exception):",
        "    pass",
        "",
        "",
        "class _Bundle:",
        "    def __init__(self, **kw):",
        "        self.__dict__.update(kw)",
        "",
        "    def __getitem__(self, key):",
        "        return self.__dict__[key]",
        "",
        "    def get(self, key, default=None):",
        "        return self.__dict__.get(key, default)",
        "",
        "    def keys(self):",
        "        return self.__dict__.keys()",
        "",
        "",
        "def assemble(component_id, repo_root, mode='cold'):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write('assemble ' + str(component_id) + ' ' + str(mode) + '\\n')",
        "    return _Bundle(",
        "        component_id=component_id,",
        "        spec_bundle_hash='sha256:abc',",
        "        spec='',",
        "        interface='',",
        "        constraints='',",
        "        dependency_interfaces={},",
        "        dependency_context={},",
        "        dependency_usage={},",
        "        vars={},",
        "        glossary='',",
        "        hint_code=None,",
        "        spec_bundle_parts={'spec': 'sha256:abc', 'dependency_code': 'sha256:abc'},",
        "    )",
        "",
        "",
        "def assemble_criterion(component_id, criterion_id, repo_root):",
        "    raise PreconditionFailure('not used')",
        "",
    ])


def license_source(log_path):
    return "\n".join([
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def gate_version(repo_root):",
        "    return 'ls@1'",
        "",
        "",
        "def scan(component_id, repo_root):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write('license scan\\n')",
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,",
        "            'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,",
        "            'blocked': False, 'matches': [], 'notified': False,",
        "            'notification_delivery_error': None, 'cache_hit': False}",
        "",
    ])


def secret_source(log_path):
    return "\n".join([
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def gate_version(repo_root):",
        "    return 'ss@1'",
        "",
        "",
        "def scan(repo_root):",
        "    with open(LOG, 'a', encoding='utf-8') as handle:",
        "        handle.write('secret scan\\n')",
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],",
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,",
        "            'notification_delivery_error': None, 'cache_hit': False}",
        "",
    ])


def component_md():
    return "\n".join([
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "assets: [fake:static/a.fake]",
        "drivers: [fake]",
        "---",
        "",
        "# Foo",
        "",
        "## Purpose",
        "",
        "A fixture component.",
        "",
    ])


def build(tmp_path):
    repo_root = tmp_path / "repo"
    outside = tmp_path / "outside"
    outside.mkdir(parents=True)
    repo_root.mkdir(parents=True)
    log_path = outside / "calls.log"

    write(repo_root / "gen" / "kind-python" / "kind_python.py", kind_python_source())
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Asset kind fake\n\nFixed text.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_source())
    config = repo_root / "fakedrv.json"
    write(config, json.dumps({"versions": {"fakedrv": "2.0"}}))
    write(repo_root / "gen" / "driver-fake" / "driver_fake.py", driver_fake_source(config))
    write(repo_root / "specs" / "components" / "foo" / "component.md", component_md())

    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source(log_path))
    write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py", "GATE_VERSION = 'cc@1'\n")
    write(repo_root / "gen" / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", "GATE_VERSION = 'vo@1'\n")
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", license_source(log_path))
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", secret_source(log_path))
    write(repo_root / "gen" / "generator" / "generator.py", "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n")
    return repo_root


def expected_values(repo_root):
    p = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(repo_root / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
        "adapter_sha256": sha(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    dr = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha(repo_root / "gen" / "driver-fake" / "driver_fake.py"),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return [p, fake], dr


def write_manifest(repo_root, assets, drivers, include_drivers=True):
    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "code_files": {},
    }
    if include_drivers:
        manifest["drivers"] = drivers
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo_root = build(tmp_path)
    e, dr = expected_values(repo_root)
    write_manifest(repo_root, e, [dr])

    write(repo_root / "fakedrv.json", json.dumps({"versions": {"fakedrv": "2.1"}}))

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo_root = build(tmp_path)
    e, dr = expected_values(repo_root)
    write_manifest(repo_root, e, [dr])

    adapter = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    with open(adapter, "a", encoding="utf-8") as handle:
        handle.write("# a comment appended by the test\n")
    assert sha(adapter) != dr["adapter_sha256"]

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo_root = build(tmp_path)
    e, dr = expected_values(repo_root)
    write_manifest(repo_root, e, [dr], include_drivers=False)

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_has_driver_and_check_hits(tmp_path):
    repo_root = build(tmp_path)
    e, dr = expected_values(repo_root)
    write_manifest(repo_root, e, [dr])

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)
    assert field(key, "drivers") == [dr]

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True