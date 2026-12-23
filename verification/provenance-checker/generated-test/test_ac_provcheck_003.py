# hotdocs-criterion: sha256:07f5a48ae04e2307731231b063e3751764f8890c7ed23026a873150ceace2134
"""AC-PROVCHECK-003: with no gen/foo/.provenance.json, check_provenance
reports a definitive miss for comp-foo, whatever spec_bundle_hash it gets."""

from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _plant_component(repo_root):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", text)


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _plant_python_adapter(root)
    _plant_component(root)
    (root / "gen" / "foo").mkdir(parents=True, exist_ok=True)
    return root


@pytest.mark.parametrize(
    "spec_bundle_hash",
    [
        "sha256:abc",
        "sha256:" + "0" * 64,
        "sha256:" + "f" * 64,
    ],
)
def test_absent_manifest_is_a_miss(repo_root, spec_bundle_hash):
    manifest = repo_root / "gen" / "foo" / ".provenance.json"
    assert not manifest.exists()

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, dict(GATE_VERSIONS), Path(repo_root)
    )

    assert field(result, "hit") is False
    # A definitive miss: nothing from any manifest is trusted or invented.
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert field(result, "reason") == "no manifest"
    # The checker is read-only: it never creates the absent manifest.
    assert not manifest.exists()