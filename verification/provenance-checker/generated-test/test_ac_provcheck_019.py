# hotdocs-criterion: sha256:e08b6e1ce262178e55721dff1e4c106ad5d593a6ef2146cc3d3e54e916a3d21b
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64

MANIFEST_GATES = {"verifier": "v@1", "compiler": "c@1", "generator": "g@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _build_repo(repo_root):
    repo_root = Path(repo_root)

    # Fake python adapter (testing.md).
    kind_python_dir = repo_root / "gen" / "kind-python"
    kind_python_dir.mkdir(parents=True)
    kind_python = kind_python_dir / "kind_python.py"
    python_provision = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    kind_python.write_text(
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(python_provision) + "\n"
    )

    # Fake asset kind.
    arch_dir = repo_root / "specs" / "architecture"
    arch_dir.mkdir(parents=True)
    definition = arch_dir / "asset-kind-fake.md"
    definition.write_text("# Asset kind fake\n\nA fixed fake definition.\n")

    kind_fake_dir = repo_root / "gen" / "kind-fake"
    kind_fake_dir.mkdir(parents=True)
    kind_fake = kind_fake_dir / "kind_fake.py"
    fake_provision = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    kind_fake.write_text(
        "KIND = " + repr("fake") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(fake_provision) + "\n"
    )

    # Component frontmatter.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    # Expected assets value E, computed after the last rewrite.
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(kind_python),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": _sha(definition),
        "adapter_sha256": _sha(kind_fake),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    assets_e = [p_entry, fake_entry]

    # The manifest.
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    manifest = {
        "spec_bundle_hash": "H",
        "gate_versions": dict(MANIFEST_GATES),
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets_e,
    }
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest, indent=2))
    return repo_root


def test_non_generator_gate_differences_are_gates_differ(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")

    first = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        repo_root,
    )
    assert field(first, "hit") is False
    assert field(first, "reason") == "gates differ"

    second = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
        repo_root,
    )
    assert field(second, "hit") is False
    assert field(second, "reason") == "gates differ"


def test_differing_generator_keeps_gate_versions_differ(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")

    result = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@2"},
        repo_root,
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"