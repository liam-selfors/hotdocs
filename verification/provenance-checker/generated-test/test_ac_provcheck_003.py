# hotdocs-criterion: sha256:97615f6022dbca57cef1ff3b870c44bab48fae184766758cf1b1fcd65a6812cb
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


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
    guidance_result = {"generator": "", "test_author": ""}
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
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


GATE_VERSIONS = {
    "compiler": "cc@1",
    "generated_test": "ta@1",
    "verifier": "vo@1",
    "license_scanner": "ls@1",
    "secret_scanner": "ss@1",
    "generator": "gen@3+v11",
}


@pytest.mark.parametrize(
    "spec_bundle_hash,make_gen_dir",
    [
        ("sha256:abc", False),
        ("sha256:" + "0" * 64, True),
        ("sha256:deadbeef", True),
    ],
)
def test_ac_provcheck_003_absent_manifest_is_a_miss(tmp_path, spec_bundle_hash, make_gen_dir):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_python_adapter(repo_root)
    _plant_component(repo_root)
    if make_gen_dir:
        (repo_root / "gen" / "foo").mkdir(parents=True, exist_ok=True)

    manifest = repo_root / "gen" / "foo" / ".provenance.json"
    assert not manifest.exists()

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, dict(GATE_VERSIONS), repo_root
    )

    assert field(result, "hit") is False
    assert field(result, "reason") == "no manifest"
    # A miss never carries partial or best-guess values.
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None

    # The check is read-only: it must not have created a manifest.
    assert not manifest.exists()