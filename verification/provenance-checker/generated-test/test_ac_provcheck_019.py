# hotdocs-criterion: sha256:b4a0c44125af20822f0829ed304e509a925efe3c6f01db024ed47eadbce18294
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


PK = "sha256:" + "a" * 64

MANIFEST_GATES = {"verifier": "v@1", "compiler": "c@1", "generator": "g@1"}


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Fake python adapter
    py_dir = repo_root / "gen" / "kind-python"
    py_dir.mkdir(parents=True)
    py_provision = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    py_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(py_provision) + "\n"
    )
    (py_dir / "kind_python.py").write_text(py_src)

    # Fake asset kind
    arch = repo_root / "specs" / "architecture"
    arch.mkdir(parents=True)
    (arch / "asset-kind-fake.md").write_text("# Asset kind fake\n\nFixed text.\n")

    fake_dir = repo_root / "gen" / "kind-fake"
    fake_dir.mkdir(parents=True)
    fake_provision = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    fake_src = (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(fake_provision) + "\n"
    )
    (fake_dir / "kind_fake.py").write_text(fake_src)

    # Component frontmatter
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

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(py_dir / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": _sha(arch / "asset-kind-fake.md"),
        "adapter_sha256": _sha(fake_dir / "kind_fake.py"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    E = [P, fake_entry]

    manifest = {
        "spec_bundle_hash": "H",
        "spec_bundle_parts": None,
        "gate_versions": dict(MANIFEST_GATES),
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
        "drivers": [],
        "code_files": {},
    }
    data = json.dumps(manifest, indent=2)
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(data)
    ver_foo = repo_root / "verification" / "foo"
    ver_foo.mkdir(parents=True)
    (ver_foo / ".provenance.json").write_text(data)

    return repo_root


def test_non_generator_gate_differences_are_gates_differ(tmp_path):
    repo_root = _build_repo(tmp_path)

    for supplied in (
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
    ):
        result = provenance_checker.check_provenance(
            "comp-foo", "H", supplied, repo_root
        )
        assert field(result, "hit") is False, supplied
        assert field(result, "reason") == "gates differ", supplied


def test_generator_difference_keeps_gate_versions_differ(tmp_path):
    repo_root = _build_repo(tmp_path)

    result = provenance_checker.check_provenance(
        "comp-foo",
        "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@2"},
        repo_root,
    )
    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"