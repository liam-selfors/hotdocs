# hotdocs-criterion: sha256:6a3c10fcb5cfd7f3c682f425363fb4761df0f56d3bfc0429c12b954e7aff4ec0
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _plant_repo(repo_root):
    # Fake python adapter (D344), so no criterion depends on the real one.
    adapter_src = (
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
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_src)

    component_md = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", component_md)


@pytest.mark.parametrize(
    "spec_bundle_hash",
    [
        "sha256:" + "a" * 64,
        "sha256:" + "0" * 64,
        "sha256:" + "f" * 64,
        "sha256:abc",
    ],
)
@pytest.mark.parametrize(
    "gate_versions",
    [
        {},
        {"verifier": "v@1"},
    ],
)
def test_absent_manifest_is_a_miss(tmp_path, spec_bundle_hash, gate_versions):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_repo(repo_root)

    manifest = repo_root / "gen" / "foo" / ".provenance.json"
    assert not manifest.exists()

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, dict(gate_versions), repo_root
    )

    assert field(result, "hit") is False
    # A definitive miss: never a partial or best-guess result (R-PROVCHECK-003).
    assert field(result, "reason") == "no manifest"
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert not manifest.exists()