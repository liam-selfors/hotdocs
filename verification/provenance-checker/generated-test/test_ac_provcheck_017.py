# hotdocs-criterion: sha256:a25a1c3c482629109f09899063939e107c584cdd64c5c82cf0ec8cc9eafc7fd3
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:abc"
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def adapter_extras():
    return (
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


def python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        + adapter_extras()
    )


def fake_kind_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        + adapter_extras()
    )


def fake_driver_source():
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "NAME = " + repr("fake") + "\n"
        "FIXTURE = " + repr("fake_session") + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    data = json.loads((Path(repo_root) / " + repr("fakedrv.json") + ").read_text())\n"
        "    return {" + repr("ok") + ": True, " + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": data[" + repr("versions") + "], "
        + repr("lockfile_sha256") + ": None}\n"
    )


def assembler_source():
    return (
        "class _Bundle:\n"
        "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
        "               'dependency_interfaces', 'dependency_context', 'dependency_usage', 'vars',\n"
        "               'glossary', 'hint_code', 'spec_bundle_parts')\n"
        "\n"
        "    def __init__(self, component_id):\n"
        "        self.component_id = component_id\n"
        "        self.spec_bundle_hash = " + repr(H) + "\n"
        "        self.spec = ''\n"
        "        self.interface = ''\n"
        "        self.constraints = ''\n"
        "        self.dependency_interfaces = {}\n"
        "        self.dependency_context = {}\n"
        "        self.dependency_usage = {}\n"
        "        self.vars = {}\n"
        "        self.glossary = ''\n"
        "        self.hint_code = None\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        if key not in self._FIELDS:\n"
        "            raise KeyError(key)\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default) if key in self._FIELDS else default\n"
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
        "def assemble(component_id, repo_root, mode=" + repr("cold") + "):\n"
        "    return _Bundle(component_id)\n"
    )


def license_source():
    result = {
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
    return (
        "def gate_version(repo_root):\n"
        "    return " + repr("ls@1") + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    result = " + repr(result) + "\n"
        "    result[" + repr("component_id") + "] = component_id\n"
        "    return result\n"
    )


def secret_source():
    result = {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    return (
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    return " + repr(result) + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    result = " + repr(result) + "\n"
        "    result[" + repr("scope") + "] = " + repr("precommit") + "\n"
        "    return result\n"
    )


def build(tmp_path, manifest_has_drivers=True):
    repo = tmp_path / "repo"
    repo.mkdir()

    # Dependency stand-ins (as AC-PROVCHECK-009).
    write(repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
          "GATE_VERSION = " + repr("cc@1") + "\n")
    write(repo / "gen" / "test-author" / "test_author.py", "GATE_VERSION = " + repr("ta@1") + "\n")
    write(repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
          "GATE_VERSION = " + repr("vo@1") + "\n")
    write(repo / "gen" / "license-scanner" / "license_scanner.py", license_source())
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py", secret_source())
    write(repo / "gen" / "generator" / "generator.py",
          "GATE_VERSION = " + repr("gen@3") + "\n" + "PROMPT_VERSION = " + repr("v11") + "\n")

    # Fake python adapter, fake asset kind, fake driver.
    kind_python = write(repo / "gen" / "kind-python" / "kind_python.py", python_adapter_source())
    definition = write(repo / "specs" / "architecture" / "asset-kind-fake.md",
                       "# Asset kind fake\n\nA fixed definition for tests.\n")
    kind_fake = write(repo / "gen" / "kind-fake" / "kind_fake.py", fake_kind_source())
    driver = write(repo / "gen" / "driver-fake" / "driver_fake.py", fake_driver_source())
    write(repo / "fakedrv.json", json.dumps({"versions": {"fakedrv": "2.0"}}))

    write(
        repo / "specs" / "components" / "foo" / "component.md",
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
        "# Foo\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(kind_python),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    E = [
        P,
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(definition),
            "adapter_sha256": sha(kind_fake),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]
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
    if manifest_has_drivers:
        manifest["drivers"] = [DR]
    write(repo / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))

    return repo, E, DR, driver


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo, E, DR, driver = build(tmp_path)
    (repo / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.1"}}), encoding="utf-8")

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo, E, DR, driver = build(tmp_path)
    text = driver.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    driver.write_text(text + "# a comment line appended by the test\n", encoding="utf-8")
    assert sha(driver) != DR["adapter_sha256"]

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo, E, DR, driver = build(tmp_path, manifest_has_drivers=False)

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_has_driver_and_check_hits(tmp_path):
    repo, E, DR, driver = build(tmp_path)

    key = provenance_checker.current_provenance_key("comp-foo", repo)
    assert list(field(key, "drivers")) == [DR]

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)
    assert field(result, "hit") is True
    assert field(result, "reason") is None