# hotdocs-criterion: sha256:4620bfbe09fde600a03a6a75edb2932afa320d1609ac881ffb5dd1d3afa52f82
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
    path.write_text(text)
    return path


def kind_python_source():
    return (
        "KIND = " + repr("python") + "\n"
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


def kind_fake_source():
    return (
        "KIND = " + repr("fake") + "\n"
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


def driver_fake_source():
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
        "from dataclasses import dataclass, field\n"
        "\n"
        "@dataclass\n"
        "class SpecBundle:\n"
        "    component_id: str\n"
        "    spec_bundle_hash: str\n"
        "    spec: str = ''\n"
        "    interface: str = ''\n"
        "    constraints: str = ''\n"
        "    dependency_interfaces: dict = field(default_factory=dict)\n"
        "    dependency_context: dict = field(default_factory=dict)\n"
        "    dependency_usage: dict = field(default_factory=dict)\n"
        "    vars: dict = field(default_factory=dict)\n"
        "    glossary: str = ''\n"
        "    hint_code: object = None\n"
        "    spec_bundle_parts: dict = field(default_factory=dict)\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    return SpecBundle(component_id=component_id, spec_bundle_hash=" + repr(H) + ",\n"
        "                      spec_bundle_parts=" + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + ")\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise PreconditionFailure('not used')\n"
    )


def license_source():
    return (
        "def gate_version(repo_root):\n"
        "    return " + repr("ls@1") + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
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


def secret_source():
    result = {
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
    return (
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    return " + repr(result) + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(dict(result, scope="precommit")) + "\n"
    )


def manifest(assets, drivers, include_drivers=True):
    m = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": drivers,
        "code_files": {},
        "depends_on": [],
    }
    if not include_drivers:
        del m["drivers"]
    return m


def write_manifest(repo_root, data):
    text = json.dumps(data, indent=2)
    write(repo_root / "gen" / "foo" / ".provenance.json", text)
    write(repo_root / "verification" / "foo" / ".provenance.json", text)


def build(repo_root, include_drivers=True):
    repo_root = Path(repo_root)
    kp = write(repo_root / "gen" / "kind-python" / "kind_python.py", kind_python_source())
    kd = write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
               "# Asset kind fake\n\nA fixed definition text.\n")
    kf = write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_source())
    df = write(repo_root / "gen" / "driver-fake" / "driver_fake.py", driver_fake_source())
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
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
          "GATE_VERSION = " + repr("cc@1") + "\n")
    write(repo_root / "gen" / "test-author" / "test_author.py",
          "GATE_VERSION = " + repr("ta@1") + "\n")
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
          "GATE_VERSION = " + repr("vo@1") + "\n")
    write(repo_root / "gen" / "license-scanner" / "license_scanner.py", license_source())
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", secret_source())
    write(repo_root / "gen" / "generator" / "generator.py",
          "GATE_VERSION = " + repr("gen@3") + "\n" + "PROMPT_VERSION = " + repr("v11") + "\n")

    P = {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": sha(kp),
         "versions": {"python": "3.12.4", "packages": PK},
         "lockfile_sha256": None}
    E = [P, {"kind": "fake", "path": "static/a.fake", "definition_sha256": sha(kd),
             "adapter_sha256": sha(kf), "versions": {"fakec": "2.0.0"},
             "lockfile_sha256": None}]
    DR = {"name": "fake", "definition_sha256": None, "adapter_sha256": sha(df),
          "versions": {"fakedrv": "2.0"}, "lockfile_sha256": None}
    write_manifest(repo_root, manifest(E, [DR], include_drivers=include_drivers))
    return {"E": E, "DR": DR, "driver_path": df}


def test_driver_versions_change_is_environment_differs(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root)
    (repo_root / "fakedrv.json").write_text(json.dumps({"versions": {"fakedrv": "2.1"}}))
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_driver_adapter_change_is_environment_differs(tmp_path):
    repo_root = tmp_path / "repo"
    fx = build(repo_root)
    with open(fx["driver_path"], "a") as fh:
        fh.write("# a comment line appended\n")
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"


def test_manifest_without_drivers_is_drivers_differ(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root, include_drivers=False)
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "drivers differ"


def test_nothing_changed_key_has_driver_and_hits(tmp_path):
    repo_root = tmp_path / "repo"
    fx = build(repo_root)
    key = provenance_checker.current_provenance_key("comp-foo", repo_root)
    assert field(key, "drivers") == [fx["DR"]]
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None