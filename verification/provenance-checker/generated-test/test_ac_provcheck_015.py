# hotdocs-criterion: sha256:c5b8424415a4bdce88f128d2059782d836b07bfbe400dc92f9c7b8059025c2df
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64

PY_ORIG = {"versions": {"python": "3.12.4", "packages": PK}, "lockfile_sha256": None}
FAKE_ORIG = {"versions": {"fakec": "2.0.0"}, "lockfile_sha256": None}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _adapter_source(kind, state_path, default_versions, with_interpreter):
    ret_tail = ", 'interpreter': '/fake/python'}" if with_interpreter else "}"
    return (
        "import json\n"
        "import pathlib\n"
        "\n"
        "KIND = " + repr(kind) + "\n"
        "STATE = " + repr(str(state_path)) + "\n"
        "DEFAULT_VERSIONS = " + repr(default_versions) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        + (
            "    return {'generator': '', 'test_author': ''}\n"
            if kind == "python"
            else "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        )
        + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = dict(DEFAULT_VERSIONS)\n"
        "    lock = None\n"
        "    p = pathlib.Path(STATE)\n"
        "    if p.is_file():\n"
        "        data = json.loads(p.read_text())\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lock = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions, 'lockfile_sha256': lock"
        + ret_tail
        + "\n"
    )


class Fixture:
    def __init__(self, base):
        self.base = Path(base)
        self.repo = self.base / "repo"
        state_dir = self.base / "state"
        state_dir.mkdir(parents=True)
        self.py_state = state_dir / "python.json"
        self.fake_state = state_dir / "fake.json"
        self.set_python(PY_ORIG)
        self.set_fake(FAKE_ORIG)

        py_dir = self.repo / "gen" / "kind-python"
        py_dir.mkdir(parents=True)
        self.py_adapter = py_dir / "kind_python.py"
        self.py_adapter.write_text(
            _adapter_source("python", self.py_state, PY_ORIG["versions"], True)
        )

        fake_dir = self.repo / "gen" / "kind-fake"
        fake_dir.mkdir(parents=True)
        self.fake_adapter = fake_dir / "kind_fake.py"
        self.fake_adapter.write_text(
            _adapter_source("fake", self.fake_state, FAKE_ORIG["versions"], False)
        )

        arch = self.repo / "specs" / "architecture"
        arch.mkdir(parents=True)
        self.definition = arch / "asset-kind-fake.md"
        self.definition.write_text("# Asset kind fake\n\nA fixed definition.\n")

        comp = self.repo / "specs" / "components" / "foo"
        comp.mkdir(parents=True)
        (comp / "component.md").write_text(
            "---\n"
            "id: comp-foo\n"
            "title: Foo\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: []\n"
            "assets: [fake:static/a.fake]\n"
            "---\n"
            "\n"
            "# Foo\n"
        )

        self.PA = sha_file(self.py_adapter)
        self.A = sha_file(self.fake_adapter)
        self.D = sha_file(self.definition)
        self.P = {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": self.PA,
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
        }
        self.F = {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": self.D,
            "adapter_sha256": self.A,
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
        self.E = [dict(self.P), dict(self.F)]
        self.write_manifest()

    def set_python(self, data):
        self.py_state.write_text(json.dumps(data))

    def set_fake(self, data):
        self.fake_state.write_text(json.dumps(data))

    def write_manifest(self, assets=None, gate_versions=None):
        manifest = {
            "spec_bundle_hash": H,
            "gate_versions": {} if gate_versions is None else gate_versions,
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": self.E if assets is None else assets,
            "drivers": [],
        }
        gen_foo = self.repo / "gen" / "foo"
        gen_foo.mkdir(parents=True, exist_ok=True)
        (gen_foo / ".provenance.json").write_text(json.dumps(manifest, indent=2))

    def check(self):
        return provenance_checker.check_provenance("comp-foo", H, {}, self.repo)


PY_CHANGED = {"versions": {"python": "3.12.5", "packages": PK}, "lockfile_sha256": None}


def _assert_env_differs(result):
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_baseline_hits(tmp_path):
    fx = Fixture(tmp_path / "base")
    result = fx.check()
    assert field(result, "hit") is True


def test_python_version_change_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    _assert_env_differs(fx.check())


def test_python_packages_change_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python({"versions": {"python": "3.12.4", "packages": X}, "lockfile_sha256": None})
    _assert_env_differs(fx.check())


def test_fake_version_change_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_fake({"versions": {"fakec": "2.1.0"}, "lockfile_sha256": None})
    _assert_env_differs(fx.check())


def test_fake_lockfile_change_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_fake({"versions": {"fakec": "2.0.0"}, "lockfile_sha256": X})
    _assert_env_differs(fx.check())


def test_python_and_fake_both_change_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.set_fake({"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X})
    _assert_env_differs(fx.check())


def test_definition_change_is_assets_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.definition.write_text("# Asset kind fake\n\nA changed definition.\n")
    assert sha_file(fx.definition) != fx.D
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_assets_only_python_is_assets_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.write_manifest(assets=[dict(fx.P)])
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_assets_reversed_is_assets_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.write_manifest(assets=list(reversed(fx.E)))
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_assets_appended_is_assets_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.write_manifest(assets=[dict(fx.P), dict(fx.F), dict(fx.F)])
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_fake_entry_missing_definition_key_is_assets_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fake_entry = dict(fx.F)
    del fake_entry["definition_sha256"]
    fx.write_manifest(assets=[dict(fx.P), fake_entry])
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_changed_adapter_hash_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fake_entry = dict(fx.F)
    fake_entry["adapter_sha256"] = X
    fx.write_manifest(assets=[dict(fx.P), fake_entry])
    _assert_env_differs(fx.check())


def test_verifier_gate_change_is_gates_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.write_manifest(gate_versions={"verifier": "v@0"})
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "gates differ"


def test_generator_gate_change_is_gate_versions_differ(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.write_manifest(gate_versions={"generator": "g@0"})
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"


def test_versions_set_back_hits(tmp_path):
    fx = Fixture(tmp_path / "c")
    fx.set_python(PY_CHANGED)
    fx.set_fake({"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X})
    _assert_env_differs(fx.check())
    fx.set_python(PY_ORIG)
    fx.set_fake(FAKE_ORIG)
    result = fx.check()
    assert field(result, "hit") is True