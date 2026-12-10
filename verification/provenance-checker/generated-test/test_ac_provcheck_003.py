# hotdocs-criterion: sha256:1edfc7baa8f12e523fb443f596f76597e823e52df241916b250e2ac660bb6fd8
import json
from pathlib import Path

import pytest

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_PYTHON_ADAPTER = (
    "KIND = " + repr("python") + "\n"
    "\n"
    "def guidance():\n"
    "    return {" + repr("generator") + ": " + repr("") + ", "
    + repr("test_author") + ": " + repr("") + "}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {"
    + repr("ok") + ": True, "
    + repr("reason") + ": " + repr("") + ", "
    + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
    + repr("packages") + ": " + repr("sha256:" + "a" * 64) + "}, "
    + repr("lockfile_sha256") + ": None, "
    + repr("interpreter") + ": " + repr("/fake/python")
    + "}\n"
)


def build_repo(repo_root: Path) -> None:
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_python.py").write_text(FAKE_PYTHON_ADAPTER)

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
    )

    # gen/foo/ exists but holds no .provenance.json
    (repo_root / "gen" / "foo").mkdir(parents=True)


@pytest.mark.parametrize(
    "spec_bundle_hash, gate_versions",
    [
        ("sha256:abc", {}),
        ("sha256:" + "0" * 64, {"compiler": "criterion-compiler@1.0.0"}),
        (
            "sha256:" + "f" * 64,
            {
                "compiler": "cc@1",
                "generated_test": "ta@1",
                "verifier": "vo@1",
                "license_scanner": "ls@1",
                "secret_scanner": "ss@1",
                "generator": "gen@3+v11",
            },
        ),
    ],
)
def test_missing_manifest_is_a_miss(tmp_path, spec_bundle_hash, gate_versions):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    manifest = repo_root / "gen" / "foo" / ".provenance.json"
    assert not manifest.exists()

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, gate_versions, repo_root
    )

    assert field(result, "hit") is False
    assert not manifest.exists()