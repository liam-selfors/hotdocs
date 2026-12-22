# hotdocs-criterion: sha256:6da0638ede09e6e4ccdedd49023e67d9c4a22b83c1bab7804365aa1f07a59653
"""AC-PROVCHECK-019 (covers R-PROVCHECK-013).

A miss on gate_versions alone whose differing entries are all non-generator
entries is reported as "gates differ"; a differing generator entry keeps
"gate_versions differ".
"""

import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64

MANIFEST_GATES = {"verifier": "v@1", "compiler": "c@1", "generator": "g@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def build_fixture(repo_root):
    # The fake python adapter.
    python_src = (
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
    python_adapter = write(repo_root / "gen" / "kind-python" / "kind_python.py", python_src)

    # The fake asset kind.
    definition = write(
        repo_root / "specs" / "architecture" / "asset-kind-fake.md",
        "# Asset kind fake\n\nFixed definition text for a test kind.\n",
    )
    fake_src = (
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
    fake_adapter = write(repo_root / "gen" / "kind-fake" / "kind_fake.py", fake_src)

    # The component's frontmatter.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "assets: [fake:static/a.fake]\n"
        "---\n"
        "\n"
        "# Foo\n",
    )

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_file(python_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    E = [
        P,
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha256_file(definition),
            "adapter_sha256": sha256_file(fake_adapter),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]

    manifest = {
        "spec_bundle_hash": "H",
        "gate_versions": dict(MANIFEST_GATES),
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": E,
    }
    write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))
    return E


@pytest.mark.parametrize(
    "supplied",
    [
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
    ],
)
def test_non_generator_gate_difference_is_gates_differ(tmp_path, supplied):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    result = provenance_checker.check_provenance("comp-foo", "H", supplied, repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "gates differ"


def test_both_non_generator_differences_in_sequence_are_gates_differ(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    first = provenance_checker.check_provenance(
        "comp-foo", "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@1"},
        repo_root,
    )
    second = provenance_checker.check_provenance(
        "comp-foo", "H",
        {"verifier": "v@2", "compiler": "c@2", "generator": "g@1"},
        repo_root,
    )

    assert field(first, "reason") == "gates differ"
    assert field(second, "reason") == "gates differ"


def test_generator_difference_keeps_gate_versions_differ(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    result = provenance_checker.check_provenance(
        "comp-foo", "H",
        {"verifier": "v@2", "compiler": "c@1", "generator": "g@2"},
        repo_root,
    )

    assert field(result, "hit") is False
    assert field(result, "reason") == "gate_versions differ"