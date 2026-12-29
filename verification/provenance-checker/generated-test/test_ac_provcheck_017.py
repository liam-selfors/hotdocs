# hotdocs-criterion: sha256:c261391658dcba65f1a5eb816c4e8a16f901b271f969e0f0ee393caddfa181f0
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source():
    return (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', "
        "'packages': 'sha256:' + 'a' * 64}, 'lockfile_sha256': None, "
        "'interpreter': '/fake/python'}\n"
    )


def fake_kind_source():
    return (
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {'fakec': '2.0.0'}, "
        "'lockfile_sha256': None}\n"
    )


def fake_driver_source():
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "NAME = 'fake'\n"
        "FIXTURE = 'fake_session'\n"
        "\n"
        "def provision(repo_root):\n"
        "    data = json.loads((Path(repo_root) / 'fakedrv.json').read_text())\n"
        "    return {'ok': True, 'reason': '', 'versions': data['versions'], "
        "'lockfile_sha256': None}\n"
    )


def assembler_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "class _Bundle:\n"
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
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, str(repo_root), mode]) + '\\n')\n"
        "    return _Bundle(component_id)\n"
    )


def license_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('license scan\\n')\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', "
        "'evaluated': False, 'reason': 'no-reference-corpus', "
        "'similarity_score': None, 'block_threshold': None, 'blocked': False, "
        "'matches': [], 'notified': False, 'notification_delivery_error': None, "
        "'cache_hit': False}\n"
    )


def secret_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class SecretScanResult:\n"
        "    def __init__(self):\n"
        "        self.scope = 'full'\n"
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
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('secret scan\\n')\n"
        "    return SecretScanResult()\n"
    )


def V():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def L():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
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


def S():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_repo(tmp_path, name):
    repo_root = tmp_path / name
    logs = tmp_path / (name + "-logs")
    logs.mkdir(parents=True)
    repo_root.mkdir(parents=True)

    write(repo_root / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind fake\n\nA fixed definition for tests.\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source())
    write(repo_root / "gen" / "driver-fake" / "driver_fake.py", fake_driver_source())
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
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
          assembler_source(logs / "assemble.log"))
    write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
          "GATE_VERSION = 'cc@1'\n")
    write(repo_root / "gen" / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
          "GATE_VERSION = 'vo@1'\n")
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py",
          license_source(logs / "license.log"))
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
          secret_source(logs / "secret.log"))
    write(repo_root / "gen" / "generator" / "generator.py",
          "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n")
    return repo_root


def expected_values(repo_root):
    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(repo_root / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": "sha256:" + "a" * 64},
        "lockfile_sha256": None,
    }
    fake = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md"),
        "adapter_sha256": sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha_of(repo_root / "gen" / "driver-fake" / "driver_fake.py"),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
    return [P, fake], DR


def write_manifest(repo_root, assets, drivers, omit_drivers=False):
    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": V(),
        "license_scan": L(),
        "secret_scan": S(),
        "assets": assets,
        "drivers": drivers,
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    if omit_drivers:
        del manifest["drivers"]
    text = json.dumps(manifest, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo_root = make_repo(tmp_path, "repo1")
    E, DR = expected_values(repo_root)
    write_manifest(repo_root, E, [DR])
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.1"}}))

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo_root = make_repo(tmp_path, "repo2")
    E, DR = expected_values(repo_root)
    write_manifest(repo_root, E, [DR])
    driver = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    driver.write_text(driver.read_text() + "# a comment\n")
    assert sha_of(driver) != DR["adapter_sha256"]

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo_root = make_repo(tmp_path, "repo3")
    E, DR = expected_values(repo_root)
    write_manifest(repo_root, E, [DR], omit_drivers=True)

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_has_driver_and_check_hits(tmp_path):
    repo_root = make_repo(tmp_path, "repo4")
    E, DR = expected_values(repo_root)
    write_manifest(repo_root, E, [DR])

    key = provenance_checker.current_provenance_key("comp-foo", repo_root)
    assert list(field(key, "drivers")) == [DR]

    result = provenance_checker.check_provenance("comp-foo", "H", {}, repo_root)
    assert field(result, "reason") is None
    assert field(result, "hit") is True