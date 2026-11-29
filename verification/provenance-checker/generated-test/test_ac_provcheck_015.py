# hotdocs-criterion: sha256:57e5e714b1fd7617bc23f88501a4796711daa66ccbf4f7a09e21250dabd4fdb5
import copy
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64

PY_DEFAULT_VERSIONS = {"python": "3.12.4", "packages": PK}
FAKE_DEFAULT_VERSIONS = {"fakec": "2.0.0"}
PY_NEW_VERSIONS = {"python": "3.12.5", "packages": PK}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def adapter_source(kind, default_versions, state_path, guidance, with_interpreter):
    src = (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = " + repr(kind) + "\n"
        "_STATE = " + repr(str(state_path)) + "\n"
        "_DEFAULT = " + repr(default_versions) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = dict(_DEFAULT)\n"
        "    lockfile = None\n"
        "    if os.path.exists(_STATE):\n"
        "        with open(_STATE, encoding='utf-8') as fh:\n"
        "            data = json.load(fh)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    result = {'ok': True, 'reason': '', 'versions': versions, 'lockfile_sha256': lockfile}\n"
    )
    if with_interpreter:
        src += "    result['interpreter'] = " + repr("/fake/python") + "\n"
    src += "    return result\n"
    return src


class Env:
    def __init__(self, tmp_path):
        self.repo = tmp_path / "repo"
        state_dir = tmp_path / "state"
        state_dir.mkdir()
        self.py_state = state_dir / "python_versions.json"
        self.fake_state = state_dir / "fake_versions.json"
        self.py_state.write_text("{}", encoding="utf-8")
        self.fake_state.write_text("{}", encoding="utf-8")

        py_dir = self.repo / "gen" / "kind-python"
        py_dir.mkdir(parents=True)
        self.py_adapter = py_dir / "kind_python.py"
        self.py_adapter.write_text(
            adapter_source(
                "python",
                PY_DEFAULT_VERSIONS,
                self.py_state,
                {"generator": "", "test_author": ""},
                True,
            ),
            encoding="utf-8",
        )

        fake_dir = self.repo / "gen" / "kind-fake"
        fake_dir.mkdir(parents=True)
        self.fake_adapter = fake_dir / "kind_fake.py"
        self.fake_adapter.write_text(
            adapter_source(
                "fake",
                FAKE_DEFAULT_VERSIONS,
                self.fake_state,
                {"generator": "G.", "test_author": "T."},
                False,
            ),
            encoding="utf-8",
        )

        arch = self.repo / "specs" / "architecture"
        arch.mkdir(parents=True)
        self.definition = arch / "asset-kind-fake.md"
        self.definition.write_text("# Asset kind fake\n\nA fixed fake definition.\n", encoding="utf-8")

        comp_dir = self.repo / "specs" / "components" / "foo"
        comp_dir.mkdir(parents=True)
        (comp_dir / "component.md").write_text(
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
            "A fixture component.\n",
            encoding="utf-8",
        )

        (self.repo / "gen" / "foo").mkdir(parents=True)
        self.manifest_path = self.repo / "gen" / "foo" / ".provenance.json"

        self.P = {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": sha(self.py_adapter),
            "versions": dict(PY_DEFAULT_VERSIONS),
            "lockfile_sha256": None,
        }
        self.F = {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(self.definition),
            "adapter_sha256": sha(self.fake_adapter),
            "versions": dict(FAKE_DEFAULT_VERSIONS),
            "lockfile_sha256": None,
        }
        self.E = [self.P, self.F]

    def set_state(self, which, data):
        path = self.py_state if which == "python" else self.fake_state
        path.write_text(json.dumps(data), encoding="utf-8")

    def write_manifest(self, assets, gate_versions=None):
        manifest = {
            "spec_bundle_hash": H,
            "gate_versions": {} if gate_versions is None else gate_versions,
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": assets,
            "drivers": [],
        }
        self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def check(self):
        return provenance_checker.check_provenance("comp-foo", H, {}, self.repo)


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


ENVIRONMENT_CASES = {
    "python_version": {"python": {"versions": PY_NEW_VERSIONS}},
    "python_packages": {"python": {"versions": {"python": "3.12.4", "packages": X}}},
    "fake_version": {"fake": {"versions": {"fakec": "2.1.0"}}},
    "fake_lockfile": {"fake": {"lockfile_sha256": X}},
    "python_and_fake": {
        "python": {"versions": PY_NEW_VERSIONS},
        "fake": {"versions": {"fakec": "2.1.0"}},
    },
}


@pytest.mark.parametrize("case", sorted(ENVIRONMENT_CASES))
def test_versions_or_lockfile_only_is_environment_differs(env, case):
    env.write_manifest(copy.deepcopy(env.E))
    for which, data in ENVIRONMENT_CASES[case].items():
        env.set_state(which, data)
    result = env.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def _assets_variant(env, case):
    E = copy.deepcopy(env.E)
    if case == "definition_changes":
        env.definition.write_text("# Asset kind fake\n\nA changed definition.\n", encoding="utf-8")
        return E
    if case == "only_python":
        return [copy.deepcopy(env.P)]
    if case == "reversed":
        return list(reversed(E))
    if case == "second_appended":
        return E + [copy.deepcopy(env.E[1])]
    if case == "fake_lacks_definition":
        del E[1]["definition_sha256"]
        return E
    raise AssertionError(case)


@pytest.mark.parametrize(
    "case",
    ["definition_changes", "only_python", "reversed", "second_appended", "fake_lacks_definition"],
)
def test_other_differences_keep_assets_differ(env, case):
    assets = _assets_variant(env, case)
    env.write_manifest(assets)
    env.set_state("python", {"versions": PY_NEW_VERSIONS})
    result = env.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_changed_adapter_with_matching_kind_path_definition_is_environment_differs(env):
    E = copy.deepcopy(env.E)
    E[1]["adapter_sha256"] = X
    assert E[1]["kind"] == "fake"
    assert E[1]["path"] == "static/a.fake"
    assert E[1]["definition_sha256"] == env.F["definition_sha256"]
    env.write_manifest(E)
    env.set_state("python", {"versions": PY_NEW_VERSIONS})
    result = env.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


@pytest.mark.parametrize(
    "gate_versions,expected",
    [
        ({"verifier": "v@0"}, "gates differ"),
        ({"generator": "g@0"}, "gate_versions differ"),
    ],
)
def test_gate_differences_take_precedence(env, gate_versions, expected):
    env.write_manifest(copy.deepcopy(env.E), gate_versions=gate_versions)
    env.set_state("python", {"versions": PY_NEW_VERSIONS})
    result = env.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == expected


def test_versions_set_back_hits(env):
    env.write_manifest(copy.deepcopy(env.E))
    env.set_state("python", {"versions": PY_NEW_VERSIONS})
    env.set_state("fake", {"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X})
    first = env.check()
    assert field(first, "hit") is False
    assert field(first, "reason") == "environment differs"

    env.set_state("python", {"versions": dict(PY_DEFAULT_VERSIONS)})
    env.set_state("fake", {"versions": dict(FAKE_DEFAULT_VERSIONS), "lockfile_sha256": None})
    result = env.check()
    assert field(result, "hit") is True
    assert field(result, "reason") is None