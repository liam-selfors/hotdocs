# hotdocs-criterion: sha256:196c9d41068a907d48a5b801e9d072bb88e9936c97edec3a7385c3d614bb2d04
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "c" * 64
PK = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "d" * 64, "dependency_code": "sha256:" + "e" * 64}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def python_adapter_source():
    return (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )


def fake_kind_source():
    return (
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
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
        "    return {'ok': True, 'reason': '', 'versions': data['versions'], 'lockfile_sha256': None}\n"
    )


def assembler_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class _Bundle:\n"
        "    def __init__(self, **kw):\n"
        "        for k, v in kw.items():\n"
        "            setattr(self, k, v)\n"
        "    def __getitem__(self, k):\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k, default)\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, str(repo_root), mode]) + '\\n')\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=" + repr(H) + ",\n"
        "        spec='',\n"
        "        interface='',\n"
        "        constraints='',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts=" + repr(PARTS) + ",\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise RuntimeError('not used')\n"
    )


def gate_constant_source(value):
    return "GATE_VERSION = " + repr(value) + "\n"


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
        "    return " + repr({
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
        }) + "\n"
    )


def secret_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('secret scan\\n')\n"
        "    return " + repr({
            "scope": "full",
            "gate_version": "ss@1",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        }) + "\n"
    )


def generator_source():
    return "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n"


def component_md():
    return (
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
        "A fixture component.\n"
    )


def build(tmp_path, manifest_drivers=True):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    repo.mkdir(parents=True, exist_ok=True)

    py_adapter = write(repo / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    fake_def = write(repo / "specs" / "architecture" / "asset-kind-fake.md", "# Asset kind: fake\n\nFixed text.\n")
    fake_adapter = write(repo / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source())
    driver = write(repo / "gen" / "driver-fake" / "driver_fake.py", fake_driver_source())
    write(repo / "fakedrv.json", json.dumps({"versions": {"fakedrv": "2.0"}}))
    write(repo / "specs" / "components" / "foo" / "component.md", component_md())

    # Dependency stand-ins for current_provenance_key.
    write(repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
          assembler_source(logs / "assemble.log"))
    write(repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py", gate_constant_source("cc@1"))
    write(repo / "gen" / "test-author" / "test_author.py", gate_constant_source("ta@1"))
    write(repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", gate_constant_source("vo@1"))
    write(repo / "gen" / "license-scanner" / "license_scanner.py", license_source(logs / "license.log"))
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py", secret_source(logs / "secret.log"))
    write(repo / "gen" / "generator" / "generator.py", generator_source())

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha(fake_def),
        "adapter_sha256": sha(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]
    DR = {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": sha(driver),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
    }
    if manifest_drivers:
        manifest["drivers"] = [DR]
    write(repo / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))

    return repo, E, DR, driver


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo, E, DR, driver = build(tmp_path)
    (repo / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.1"}}))

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo, E, DR, driver = build(tmp_path)
    with open(driver, "a") as f:
        f.write("# a comment appended to the adapter\n")
    assert sha(driver) != DR["adapter_sha256"]

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo, E, DR, driver = build(tmp_path, manifest_drivers=False)

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_has_driver_and_check_hits(tmp_path):
    repo, E, DR, driver = build(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo)
    assert field(key, "drivers") == [DR]

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)
    assert field(result, "hit") is True
    assert field(result, "reason") is None