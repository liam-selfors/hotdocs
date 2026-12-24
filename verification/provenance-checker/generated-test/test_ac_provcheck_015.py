# hotdocs-criterion: sha256:1bf7d3cc7650478f938079dc3a1497f59b44894781fb1285972c0429cb0e3f0a
import copy
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64

PY_CHANGED_VERSIONS = {"python": "3.12.5", "packages": PK}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_source(state_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_STATE = " + repr(str(state_path)) + "\n"
        "_PK = " + repr(PK) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def _state():\n"
        "    if os.path.exists(_STATE):\n"
        "        with open(_STATE, encoding='utf-8') as f:\n"
        "            return json.load(f)\n"
        "    return {}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    state = _state()\n"
        "    versions = state.get('versions', {'python': '3.12.4', 'packages': _PK})\n"
        "    lockfile = state.get('lockfile_sha256', None)\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile, 'interpreter': '/fake/python'}\n"
    )


def fake_adapter_source(state_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'fake'\n"
        "_STATE = " + repr(str(state_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "\n"
        "def _state():\n"
        "    if os.path.exists(_STATE):\n"
        "        with open(_STATE, encoding='utf-8') as f:\n"
        "            return json.load(f)\n"
        "    return {}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    state = _state()\n"
        "    versions = state.get('versions', {'fakec': '2.0.0'})\n"
        "    lockfile = state.get('lockfile_sha256', None)\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile}\n"
    )


DEFINITION_TEXT = "# Asset kind fake\n\nA fixed definition for the fake kind.\n"

COMPONENT_MD = (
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
    "\n"
    "## Purpose\n"
    "\n"
    "A fixture component.\n"
)


class Fixture:
    def __init__(self, tmp_path):
        self.root = tmp_path / "repo"
        state_dir = tmp_path / "state"
        state_dir.mkdir(parents=True)
        self.py_state = state_dir / "python.json"
        self.fake_state = state_dir / "fake.json"
        self.py_state.write_text("{}", encoding="utf-8")
        self.fake_state.write_text("{}", encoding="utf-8")

        py_adapter = self.root / "gen" / "kind-python" / "kind_python.py"
        py_adapter.parent.mkdir(parents=True)
        py_adapter.write_text(python_adapter_source(self.py_state), encoding="utf-8")

        fake_adapter = self.root / "gen" / "kind-fake" / "kind_fake.py"
        fake_adapter.parent.mkdir(parents=True)
        fake_adapter.write_text(fake_adapter_source(self.fake_state), encoding="utf-8")

        self.definition = self.root / "specs" / "architecture" / "asset-kind-fake.md"
        self.definition.parent.mkdir(parents=True)
        self.definition.write_text(DEFINITION_TEXT, encoding="utf-8")

        component = self.root / "specs" / "components" / "foo" / "component.md"
        component.parent.mkdir(parents=True)
        component.write_text(COMPONENT_MD, encoding="utf-8")

        (self.root / "gen" / "foo").mkdir(parents=True)
        (self.root / "verification" / "foo").mkdir(parents=True)

        PA = sha_file(py_adapter)
        A = sha_file(fake_adapter)
        D = sha_file(self.definition)
        self.P = {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": PA,
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
        }
        self.F = {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": D,
            "adapter_sha256": A,
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
        self.E = [self.P, self.F]
        self.write_manifest(self.E)

    def E_copy(self):
        return copy.deepcopy(self.E)

    def write_manifest(self, assets, gate_versions=None):
        manifest = {
            "spec_bundle_hash": H,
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
            "gate_versions": {} if gate_versions is None else gate_versions,
            "provenance_hit": False,
            "generated_at": "2026-01-01T00:00:00Z",
            "verification_run_id": "foo-attempt-1",
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": assets,
            "drivers": [],
            "code_files": {},
            "depends_on": [],
        }
        data = json.dumps(manifest, indent=2)
        (self.root / "gen" / "foo" / ".provenance.json").write_text(data, encoding="utf-8")
        (self.root / "verification" / "foo" / ".provenance.json").write_text(data, encoding="utf-8")

    def set_python(self, state):
        self.py_state.write_text(json.dumps(state), encoding="utf-8")

    def set_fake(self, state):
        self.fake_state.write_text(json.dumps(state), encoding="utf-8")

    def reset_versions(self):
        self.set_python({})
        self.set_fake({})

    def check(self):
        return provenance_checker.check_provenance("comp-foo", H, {}, self.root)


def assert_miss(result, reason):
    assert field(result, "hit") is False, result
    assert field(result, "reason") == reason, result


def test_baseline_hits(tmp_path):
    fx = Fixture(tmp_path)
    result = fx.check()
    assert field(result, "hit") is True, result
    assert field(result, "reason") is None


def test_versions_or_lockfile_alone_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path)

    cases = [
        ({"versions": {"python": "3.12.5", "packages": PK}}, None),
        ({"versions": {"python": "3.12.4", "packages": X}}, None),
        (None, {"versions": {"fakec": "2.1.0"}}),
        (None, {"lockfile_sha256": X}),
        ({"versions": {"python": "3.12.5", "packages": PK}}, {"versions": {"fakec": "2.1.0"}}),
    ]
    for py, fake in cases:
        fx.reset_versions()
        fx.write_manifest(fx.E_copy())
        if py is not None:
            fx.set_python(py)
        if fake is not None:
            fx.set_fake(fake)
        assert_miss(fx.check(), "environment differs")


def test_other_asset_differences_keep_assets_differ(tmp_path):
    fx = Fixture(tmp_path)

    # The definition file changes.
    fx.reset_versions()
    fx.set_python({"versions": PY_CHANGED_VERSIONS})
    fx.write_manifest(fx.E_copy())
    fx.definition.write_text(DEFINITION_TEXT + "\nChanged.\n", encoding="utf-8")
    assert_miss(fx.check(), "assets differ")
    fx.definition.write_text(DEFINITION_TEXT, encoding="utf-8")

    # The manifest's assets is [P].
    fx.write_manifest([copy.deepcopy(fx.P)])
    assert_miss(fx.check(), "assets differ")

    # The manifest's assets is E reversed.
    fx.write_manifest(list(reversed(fx.E_copy())))
    assert_miss(fx.check(), "assets differ")

    # The manifest's assets is E with its second entry appended.
    extended = fx.E_copy()
    extended.append(copy.deepcopy(fx.E[1]))
    fx.write_manifest(extended)
    assert_miss(fx.check(), "assets differ")

    # The manifest's fake entry lacks definition_sha256.
    lacking = fx.E_copy()
    del lacking[1]["definition_sha256"]
    fx.write_manifest(lacking)
    assert_miss(fx.check(), "assets differ")


def test_changed_adapter_is_environment_differs(tmp_path):
    fx = Fixture(tmp_path)
    fx.set_python({"versions": PY_CHANGED_VERSIONS})
    assets = fx.E_copy()
    assets[1]["adapter_sha256"] = X
    assert assets[1]["kind"] == fx.F["kind"]
    assert assets[1]["path"] == fx.F["path"]
    assert assets[1]["definition_sha256"] == fx.F["definition_sha256"]
    fx.write_manifest(assets)
    assert_miss(fx.check(), "environment differs")


def test_gate_differences_come_first(tmp_path):
    fx = Fixture(tmp_path)
    fx.set_python({"versions": PY_CHANGED_VERSIONS})

    fx.write_manifest(fx.E_copy(), gate_versions={"verifier": "v@0"})
    assert_miss(fx.check(), "gates differ")

    fx.write_manifest(fx.E_copy(), gate_versions={"generator": "g@0"})
    assert_miss(fx.check(), "gate_versions differ")


def test_versions_set_back_hits(tmp_path):
    fx = Fixture(tmp_path)
    fx.set_python({"versions": PY_CHANGED_VERSIONS})
    fx.set_fake({"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X})
    assert_miss(fx.check(), "environment differs")

    fx.reset_versions()
    result = fx.check()
    assert field(result, "hit") is True, result
    assert field(result, "reason") is None