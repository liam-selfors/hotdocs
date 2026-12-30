# hotdocs-criterion: sha256:c0788b3b5e675b7c31fb539c89e31a467d6c5e8125c23fb3717f27791db1b238
import copy
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64
X = "sha256:" + "b" * 64
H = "sha256:" + "c" * 64


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def python_adapter_source(cfg_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = \"python\"\n"
        "_CFG = " + repr(str(cfg_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"generator\": \"\", \"test_author\": \"\"}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {\"python\": \"3.12.4\", \"packages\": \"sha256:\" + \"a\" * 64}\n"
        "    lock = None\n"
        "    if os.path.isfile(_CFG):\n"
        "        with open(_CFG) as f:\n"
        "            data = json.load(f)\n"
        "        if \"versions\" in data:\n"
        "            versions = data[\"versions\"]\n"
        "        if \"lockfile_sha256\" in data:\n"
        "            lock = data[\"lockfile_sha256\"]\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": versions,\n"
        "            \"lockfile_sha256\": lock, \"interpreter\": \"/fake/python\"}\n"
    )


def fake_adapter_source(cfg_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = \"fake\"\n"
        "_CFG = " + repr(str(cfg_path)) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"generator\": \"G.\", \"test_author\": \"T.\"}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = {\"fakec\": \"2.0.0\"}\n"
        "    lock = None\n"
        "    if os.path.isfile(_CFG):\n"
        "        with open(_CFG) as f:\n"
        "            data = json.load(f)\n"
        "        if \"versions\" in data:\n"
        "            versions = data[\"versions\"]\n"
        "        if \"lockfile_sha256\" in data:\n"
        "            lock = data[\"lockfile_sha256\"]\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": versions,\n"
        "            \"lockfile_sha256\": lock}\n"
    )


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
    "A fixture component.\n"
)

DEFINITION_TEXT = "# Asset kind fake\n\nA fixed definition.\n"


def verification_report():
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


def license_scan():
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


def secret_scan():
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


class Env:
    def __init__(self, tmp_path):
        self.repo_root = tmp_path / "repo"
        self.repo_root.mkdir()
        self.py_cfg = tmp_path / "python_cfg.json"
        self.fake_cfg = tmp_path / "fake_cfg.json"
        self.py_cfg.write_text("{}")
        self.fake_cfg.write_text("{}")

        py_adapter = self.repo_root / "gen" / "kind-python" / "kind_python.py"
        py_adapter.parent.mkdir(parents=True)
        py_adapter.write_text(python_adapter_source(self.py_cfg))

        fake_adapter = self.repo_root / "gen" / "kind-fake" / "kind_fake.py"
        fake_adapter.parent.mkdir(parents=True)
        fake_adapter.write_text(fake_adapter_source(self.fake_cfg))

        self.definition = self.repo_root / "specs" / "architecture" / "asset-kind-fake.md"
        self.definition.parent.mkdir(parents=True)
        self.definition.write_text(DEFINITION_TEXT)

        comp = self.repo_root / "specs" / "components" / "foo" / "component.md"
        comp.parent.mkdir(parents=True)
        comp.write_text(COMPONENT_MD)

        self.PA = sha(py_adapter)
        self.A = sha(fake_adapter)
        self.D = sha(self.definition)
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
        self.E = [self.P, self.F]
        self.write_manifest(self.E)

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
            "gate_versions": dict(gate_versions or {}),
            "provenance_hit": False,
            "generated_at": "2026-01-01T00:00:00Z",
            "verification_run_id": "foo-attempt-1",
            "verification_report": verification_report(),
            "license_scan": license_scan(),
            "secret_scan": secret_scan(),
            "assets": copy.deepcopy(assets),
            "drivers": [],
            "code_files": {},
            "depends_on": [],
            "indirect_code": None,
            "testing_hash": None,
        }
        data = json.dumps(manifest, indent=2).encode("utf-8")
        for sub in ("gen", "verification"):
            path = self.repo_root / sub / "foo" / ".provenance.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def set_python(self, cfg):
        self.py_cfg.write_text(json.dumps(cfg))

    def set_fake(self, cfg):
        self.fake_cfg.write_text(json.dumps(cfg))

    def reset(self):
        self.set_python({})
        self.set_fake({})
        self.definition.write_text(DEFINITION_TEXT)
        self.write_manifest(self.E)

    def check(self):
        result = provenance_checker.check_provenance("comp-foo", H, {}, self.repo_root)
        return field(result, "hit"), field(result, "reason")


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


NEW_PY = {"versions": {"python": "3.12.5", "packages": PK}}


def test_versions_or_lockfile_alone_is_environment_differs(env):
    cases = [
        ("python version", lambda: env.set_python(NEW_PY)),
        ("python packages", lambda: env.set_python({"versions": {"python": "3.12.4", "packages": X}})),
        ("fake version", lambda: env.set_fake({"versions": {"fakec": "2.1.0"}})),
        ("fake lockfile", lambda: env.set_fake({"lockfile_sha256": X})),
        ("both", lambda: (env.set_python(NEW_PY), env.set_fake({"versions": {"fakec": "2.1.0"}}))),
    ]
    for name, apply in cases:
        env.reset()
        apply()
        hit, reason = env.check()
        assert hit is False, name
        assert reason == "environment differs", name


def test_other_asset_differences_keep_assets_differ(env):
    def change_definition():
        env.definition.write_text(DEFINITION_TEXT + "Changed.\n")

    def only_python():
        env.write_manifest([env.P])

    def reversed_e():
        env.write_manifest(list(reversed(env.E)))

    def appended():
        env.write_manifest(env.E + [env.E[1]])

    def lacks_definition():
        fake = dict(env.F)
        del fake["definition_sha256"]
        env.write_manifest([env.P, fake])

    cases = [
        ("definition changed", change_definition),
        ("assets [P]", only_python),
        ("E reversed", reversed_e),
        ("E second appended", appended),
        ("fake lacks definition_sha256", lacks_definition),
    ]
    for name, apply in cases:
        env.reset()
        env.set_python(NEW_PY)
        apply()
        hit, reason = env.check()
        assert hit is False, name
        assert reason == "assets differ", name


def test_changed_adapter_is_environment_differs(env):
    env.reset()
    env.set_python(NEW_PY)
    fake = dict(env.F)
    fake["adapter_sha256"] = X
    env.write_manifest([env.P, fake])
    hit, reason = env.check()
    assert hit is False
    assert reason == "environment differs"


def test_gate_differences_come_first(env):
    env.reset()
    env.set_python(NEW_PY)
    env.write_manifest(env.E, gate_versions={"verifier": "v@0"})
    hit, reason = env.check()
    assert hit is False
    assert reason == "gates differ"

    env.write_manifest(env.E, gate_versions={"generator": "g@0"})
    hit, reason = env.check()
    assert hit is False
    assert reason == "gate_versions differ"


def test_versions_set_back_hit(env):
    env.set_python(NEW_PY)
    env.set_fake({"versions": {"fakec": "2.1.0"}, "lockfile_sha256": X})
    hit, reason = env.check()
    assert hit is False

    env.reset()
    hit, reason = env.check()
    assert hit is True
    assert reason is None