# hotdocs-criterion: sha256:879ad7befb82c6c02b77bb0827d9209b2b88a2858f3569266d6d192369e8a123
"""AC-PROVCHECK-003: no gen/foo/.provenance.json means a definitive miss.

Given gen/foo/.provenance.json does not exist
When check_provenance is called for comp-foo with any spec_bundle_hash
Then the result's hit is false
"""

import hashlib
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "cc@1",
    "generated_test": "ta@1",
    "verifier": "vo@1",
    "license_scanner": "ls@1",
    "secret_scanner": "ss@1",
    "generator": "gen@3+v11",
}


def _plant_fixture(repo_root: Path) -> None:
    # Fake python adapter, so nothing depends on the real environment.
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    (kind_dir / "kind_python.py").write_text(src, encoding="utf-8")

    # comp-foo, unsealed, declaring no assets.
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
        "A fixture component.\n",
        encoding="utf-8",
    )

    # gen/foo/ exists but holds no manifest; neither does verification/foo/.
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "verification" / "foo").mkdir(parents=True)


@pytest.mark.parametrize(
    "spec_bundle_hash",
    [
        "sha256:abc",
        "sha256:" + "0" * 64,
        "sha256:" + hashlib.sha256(b"anything").hexdigest(),
    ],
)
def test_absent_manifest_is_a_miss(tmp_path, spec_bundle_hash):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_fixture(repo_root)

    assert not (repo_root / "gen" / "foo" / ".provenance.json").exists()

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, dict(GATE_VERSIONS), repo_root
    )

    assert field(result, "hit") is False
    # A definitive miss: nothing from any manifest is reported.
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert field(result, "reason") == "no manifest"
    assert field(result, "code_changes") == []
    assert field(result, "environment_changes") == []
    assert field(result, "environment_error") is None