# hotdocs-criterion: sha256:07af40e4ff197f7ae2aa265cffcd040f50a0ad043d4a6be0eec2e61f80ede915
import copy
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    Path(path).write_text(json.dumps(data), encoding="utf-8")


def python_adapter_source(cfg_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'python'\n"
        "_CFG = " + repr(str(cfg_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {'python': '3.12.4', 'packages': " + repr(PK) + "}\n"
        "    lockfile = None\n"
        "    if os.path.exists(_CFG):\n"
        "        with open(_CFG, encoding='utf-8') as fh:\n"
        "            data = json.load(fh)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile, 'interpreter': '/fake/python'}\n"
    )


def fake_adapter_source(cfg_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = 'fake'\n"
        "_CFG = " + repr(str(cfg_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {'fakec': '2.0.0'}\n"
        "    lockfile = None\n"
        "    if os.path.exists(_CFG):\n"
        "        with open(_CFG, encoding='utf-8') as fh:\n"
        "            data = json.load(fh)\n"
        "        if 'versions' in data:\n"
        "            versions = data['versions']\n"
        "        if 'lockfile_sha256' in data:\n"
        "            lockfile = data['lockfile_sha256']\n"
        "    return {'ok': True, 'reason': '', 'versions': versions,\n"
        "            'lockfile_sha256': lockfile}\n"
    )


DEFINITION_TEXT = "# Asset kind fake\n\nA fixed definition for tests.\n"


class Env:
    def __init__(self, tmp_path):
        self.repo_root = tmp_path / "repo"
        side = tmp_path / "side"
        side.mkdir()
        self.py_cfg = side / "python_versions.json"
        self.fake_cfg = side / "fake_versions.json"
        write_json(self.py_cfg, {})
        write_json(self.fake_cfg, {})

        r = self.repo_root
        (r / "gen" / "kind-python").mkdir(parents=True)
        self.py_adapter = r / "gen" / "kind-python" / "kind_python.py"
        self.py_adapter.write_text(python_adapter_source(self.py_cfg), encoding="utf-8")

        (r / "gen" / "kind-fake").mkdir(parents=True)
        self.fake_adapter = r / "gen" / "kind-fake" / "kind_fake.py"
        self.fake_adapter.write_text(fake_adapter_source(self.fake_cfg), encoding="utf-8")

        (r / "specs" / "architecture").mkdir(parents=True)
        self.definition = r / "specs" / "architecture" / "asset-kind-fake.md"
        self.definition.write_text(DEFINITION_TEXT, encoding="utf-8")

        (r / "specs" / "components" / "foo").mkdir(parents=True)
        (r / "specs" / "components" / "foo" / "component.md").write_text(
            "---\n"
            "id: comp-foo\n"
            "title: Foo\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "assets: [fake:static/a.fake]\n"
            "---\n"
            "\n"
            "# Foo\n",
            encoding="utf-8",
        )
        (r / "gen" / "foo").mkdir(parents=True)

        pa = sha_file(self.py_adapter)
        a = sha_file(self.fake_adapter)
        d = sha_file(self.definition)
        self.P = {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": pa,
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
        }
        self.F = {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": d,
            "adapter_sha256": a,
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
        self.E = [self.P, self.F]

    def write_manifest(self, assets, gate_versions=None):
        manifest = {
            "spec_bundle_hash": H,
            "gate_versions": {} if gate_versions is None else gate_versions,
            "verification_report": {"criteria": []},
            "license_scan": {},
            "secret_scan": {},
            "assets": copy.deepcopy(assets),
        }
        write_json(self.repo_root / "gen" / "foo" / ".provenance.json", manifest)

    def reset_versions(self):
        write_json(self.py_cfg, {})
        write_json(self.fake_cfg, {})

    def python_newer(self):
        write_json(self.py_cfg, {"versions": {"python": "3.12.5", "packages": PK}})

    def check(self):
        return provenance_checker.check_provenance("comp-foo", H, {}, self.repo_root)


def assert_miss(result, reason):
    assert field(result, "hit") is False
    assert field(result, "reason") == reason


def test_versions_or_lockfile_only_is_environment_differs(tmp_path):
    env = Env(tmp_path)
    env.write_manifest(env.E)

    cases = [
        ({"versions": {"python": "3.12.5", "packages": PK}}, {}),
        ({"versions": {"python": "3.12.4", "packages": X}}, {}),
        ({}, {"versions": {"fakec": "2.1.0"}}),
        ({}, {"lockfile_sha256": X}),
        ({"versions": {"python": "3.12.5", "packages": PK}},
         {"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X}),
    ]
    for py_cfg, fake_cfg in cases:
        write_json(env.py_cfg, py_cfg)
        write_json(env.fake_cfg, fake_cfg)
        assert_miss(env.check(), "environment differs")
        env.reset_versions()


def test_other_differences_keep_assets_differ(tmp_path):
    env = Env(tmp_path)

    # the definition file changes
    env.python_newer()
    env.write_manifest(env.E)
    env.definition.write_text(DEFINITION_TEXT + "changed\n", encoding="utf-8")
    assert_miss(env.check(), "assets differ")
    env.definition.write_text(DEFINITION_TEXT, encoding="utf-8")

    # the manifest's assets is [P]
    env.write_manifest([env.P])
    assert_miss(env.check(), "assets differ")

    # E reversed
    env.write_manifest(list(reversed(env.E)))
    assert_miss(env.check(), "assets differ")

    # E's second entry appended
    env.write_manifest(env.E + [env.E[1]])
    assert_miss(env.check(), "assets differ")

    # fake entry lacks definition_sha256
    fake_entry = copy.deepcopy(env.F)
    del fake_entry["definition_sha256"]
    env.write_manifest([env.P, fake_entry])
    assert_miss(env.check(), "assets differ")


def test_changed_adapter_is_environment_differs(tmp_path):
    env = Env(tmp_path)
    env.python_newer()
    fake_entry = copy.deepcopy(env.F)
    fake_entry["adapter_sha256"] = X
    env.write_manifest([env.P, fake_entry])
    assert_miss(env.check(), "environment differs")


def test_gate_reasons_come_first(tmp_path):
    env = Env(tmp_path)
    env.python_newer()

    env.write_manifest(env.E, gate_versions={"verifier": "v@0"})
    assert_miss(env.check(), "gates differ")

    env.write_manifest(env.E, gate_versions={"generator": "g@0"})
    assert_miss(env.check(), "gate_versions differ")


def test_versions_set_back_hits(tmp_path):
    env = Env(tmp_path)
    env.write_manifest(env.E)
    env.python_newer()
    assert_miss(env.check(), "environment differs")

    env.reset_versions()
    result = env.check()
    assert field(result, "hit") is True
    assert field(result, "reason") is None