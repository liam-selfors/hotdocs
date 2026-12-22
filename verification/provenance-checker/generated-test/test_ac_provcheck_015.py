# hotdocs-criterion: sha256:da9a849fd9ecad0a89d186c4d63f7708275fdcf8a3437a74a2c70d5072bcbb9b
import copy
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64

PY_DEFAULT_VERSIONS = {"python": "3.12.4", "packages": PK}
FAKE_DEFAULT_VERSIONS = {"fakec": "2.0.0"}

DEFINITION_TEXT = "# Asset kind fake\n\nA fixed definition for tests.\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_source(versions_file):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_VERSIONS_FILE = " + repr(str(versions_file)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = " + repr(PY_DEFAULT_VERSIONS) + "\n"
        "    lockfile = None\n"
        "    if os.path.exists(_VERSIONS_FILE):\n"
        "        with open(_VERSIONS_FILE, encoding='utf-8') as f:\n"
        "            data = json.load(f)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile, 'interpreter': '/fake/python'}\n"
    )


def fake_adapter_source(versions_file):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'fake'\n"
        "_VERSIONS_FILE = " + repr(str(versions_file)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = " + repr(FAKE_DEFAULT_VERSIONS) + "\n"
        "    lockfile = None\n"
        "    if os.path.exists(_VERSIONS_FILE):\n"
        "        with open(_VERSIONS_FILE, encoding='utf-8') as f:\n"
        "            data = json.load(f)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile}\n"
    )


PROVENANCE_WRITER_SOURCE = (
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    raise NotImplementedError('stand-in')\n"
    "\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    raise NotImplementedError('stand-in')\n"
    "\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "assets: [fake:static/a.fake]\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "A fixture component.\n"
)


class Env:
    def __init__(self, tmp_path):
        self.repo_root = tmp_path / "repo"
        self.repo_root.mkdir()
        self.py_versions_file = tmp_path / "python_versions.json"
        self.fake_versions_file = tmp_path / "fake_versions.json"

        py_adapter = self.repo_root / "gen" / "kind-python" / "kind_python.py"
        py_adapter.parent.mkdir(parents=True)
        py_adapter.write_text(python_adapter_source(self.py_versions_file), encoding="utf-8")

        fake_adapter = self.repo_root / "gen" / "kind-fake" / "kind_fake.py"
        fake_adapter.parent.mkdir(parents=True)
        fake_adapter.write_text(fake_adapter_source(self.fake_versions_file), encoding="utf-8")

        self.definition = self.repo_root / "specs" / "architecture" / "asset-kind-fake.md"
        self.definition.parent.mkdir(parents=True)
        self.definition.write_text(DEFINITION_TEXT, encoding="utf-8")

        component = self.repo_root / "specs" / "components" / "foo" / "component.md"
        component.parent.mkdir(parents=True)
        component.write_text(COMPONENT_MD, encoding="utf-8")

        writer = self.repo_root / "gen" / "provenance-writer" / "provenance_writer.py"
        writer.parent.mkdir(parents=True)
        writer.write_text(PROVENANCE_WRITER_SOURCE, encoding="utf-8")

        (self.repo_root / "gen" / "foo").mkdir(parents=True)
        (self.repo_root / "verification" / "foo").mkdir(parents=True)

        self.reset_versions()

        PA = sha256_file(py_adapter)
        A = sha256_file(fake_adapter)
        D = sha256_file(self.definition)
        self.P = {
            "kind": "python", "path": ".", "definition_sha256": None,
            "adapter_sha256": PA,
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
        }
        self.FAKE = {
            "kind": "fake", "path": "static/a.fake", "definition_sha256": D,
            "adapter_sha256": A, "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
        self.E = [self.P, self.FAKE]

    def set_python(self, versions, lockfile=None):
        self.py_versions_file.write_text(
            json.dumps({"versions": versions, "lockfile_sha256": lockfile}), encoding="utf-8")

    def set_fake(self, versions, lockfile=None):
        self.fake_versions_file.write_text(
            json.dumps({"versions": versions, "lockfile_sha256": lockfile}), encoding="utf-8")

    def reset_versions(self):
        self.set_python(dict(PY_DEFAULT_VERSIONS))
        self.set_fake(dict(FAKE_DEFAULT_VERSIONS))

    def write_manifest(self, assets, gate_versions=None):
        manifest = {
            "spec_bundle_hash": H,
            "gate_versions": gate_versions if gate_versions is not None else {},
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": copy.deepcopy(assets),
            "drivers": [],
            "code_files": {},
        }
        data = json.dumps(manifest, indent=2).encode("utf-8")
        (self.repo_root / "gen" / "foo" / ".provenance.json").write_bytes(data)
        (self.repo_root / "verification" / "foo" / ".provenance.json").write_bytes(data)

    def check(self):
        return provenance_checker.check_provenance("comp-foo", H, {}, self.repo_root)


def assert_miss(result, reason, label):
    assert field(result, "hit") is False, label
    assert field(result, "reason") == reason, (label, field(result, "reason"))


def test_versions_or_lockfile_change_alone_is_environment_differs(tmp_path):
    env = Env(tmp_path)
    env.write_manifest(env.E)

    env.set_python({"python": "3.12.5", "packages": PK})
    assert_miss(env.check(), "environment differs", "python version")
    env.reset_versions()

    env.set_python({"python": "3.12.4", "packages": X})
    assert_miss(env.check(), "environment differs", "python packages")
    env.reset_versions()

    env.set_fake({"fakec": "2.1.0"})
    assert_miss(env.check(), "environment differs", "fake version")
    env.reset_versions()

    env.set_fake(dict(FAKE_DEFAULT_VERSIONS), lockfile=X)
    assert_miss(env.check(), "environment differs", "fake lockfile")
    env.reset_versions()

    env.set_python({"python": "3.12.5", "packages": PK})
    env.set_fake({"fakec": "2.1.0"}, lockfile=X)
    assert_miss(env.check(), "environment differs", "both change")
    env.reset_versions()


def test_any_other_difference_keeps_assets_differ(tmp_path):
    env = Env(tmp_path)
    env.set_python({"python": "3.12.5", "packages": PK})

    # The definition file changes.
    env.write_manifest(env.E)
    original = env.definition.read_bytes()
    env.definition.write_text(DEFINITION_TEXT + "Changed.\n", encoding="utf-8")
    assert_miss(env.check(), "assets differ", "definition changed")
    env.definition.write_bytes(original)

    # The manifest's assets is [P].
    env.write_manifest([env.P])
    assert_miss(env.check(), "assets differ", "assets [P]")

    # E reversed.
    env.write_manifest(list(reversed(env.E)))
    assert_miss(env.check(), "assets differ", "E reversed")

    # E with its second entry appended.
    env.write_manifest(env.E + [env.E[1]])
    assert_miss(env.check(), "assets differ", "E with second entry appended")

    # The fake entry lacks definition_sha256.
    fake_entry = copy.deepcopy(env.FAKE)
    del fake_entry["definition_sha256"]
    env.write_manifest([env.P, fake_entry])
    assert_miss(env.check(), "assets differ", "fake entry lacks definition_sha256")


def test_changed_adapter_alone_is_environment_differs(tmp_path):
    env = Env(tmp_path)
    env.set_python({"python": "3.12.5", "packages": PK})
    fake_entry = copy.deepcopy(env.FAKE)
    fake_entry["adapter_sha256"] = X
    env.write_manifest([env.P, fake_entry])
    assert_miss(env.check(), "environment differs", "adapter changed")


def test_gate_differences_come_first(tmp_path):
    env = Env(tmp_path)
    env.set_python({"python": "3.12.5", "packages": PK})

    env.write_manifest(env.E, gate_versions={"verifier": "v@0"})
    assert_miss(env.check(), "gates differ", "verifier gate")

    env.write_manifest(env.E, gate_versions={"generator": "g@0"})
    assert_miss(env.check(), "gate_versions differ", "generator gate")


def test_versions_set_back_hit(tmp_path):
    env = Env(tmp_path)
    env.write_manifest(env.E)
    env.set_python({"python": "3.12.5", "packages": PK})
    env.set_fake({"fakec": "2.1.0"}, lockfile=X)
    assert field(env.check(), "hit") is False

    env.reset_versions()
    result = env.check()
    assert field(result, "hit") is True, field(result, "reason")
    assert field(result, "reason") is None