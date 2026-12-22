# hotdocs-criterion: sha256:87c5b344796dc7465b650cf4f8ac90e2035850f0160f6a0d438c652d7ca5370a
import hashlib
import json
import os
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _kind_python_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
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


def _build_repo(repo_root):
    kind_python = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(kind_python, _kind_python_source())
    pa = "sha256:" + hashlib.sha256(kind_python.read_bytes()).hexdigest()

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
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
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest = {
        "spec_bundle_hash": "sha256:abc",
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
    }
    manifest_path = repo_root / "gen" / "foo" / ".provenance.json"
    _write(manifest_path, json.dumps(manifest, indent=2) + "\n")
    # Push the mtime into the past so any rewrite is visible even with coarse timestamps.
    past = 1_600_000_000
    os.utime(manifest_path, (past, past))
    return manifest_path


def _snapshot(root):
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        snap[str(d.relative_to(root)) + "/"] = None
        for name in filenames:
            p = d / name
            st = p.stat()
            snap[str(p.relative_to(root))] = (p.read_bytes(), st.st_mtime_ns)
    return snap


@pytest.mark.parametrize(
    "spec_bundle_hash, gate_versions",
    [
        ("sha256:abc", {}),  # matches the manifest: a hit
        ("sha256:def", {}),  # spec_bundle_hash differs: a miss
        ("sha256:abc", {"compiler": "cc@2"}),  # gate_versions differ: a miss
    ],
)
def test_check_provenance_is_read_only(tmp_path, spec_bundle_hash, gate_versions):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    manifest_path = _build_repo(repo_root)

    before_bytes = manifest_path.read_bytes()
    before_mtime = manifest_path.stat().st_mtime_ns
    before_tree = _snapshot(repo_root)

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, gate_versions, repo_root
    )
    assert isinstance(field(result, "hit"), bool)

    assert manifest_path.is_file()
    assert manifest_path.read_bytes() == before_bytes
    assert manifest_path.stat().st_mtime_ns == before_mtime

    after_tree = _snapshot(repo_root)
    assert set(after_tree) == set(before_tree), (
        "files added or removed: "
        + repr(sorted(set(after_tree) ^ set(before_tree)))
    )
    for key, value in before_tree.items():
        assert after_tree[key] == value, "file changed: " + key


def test_check_provenance_hit_then_miss_leaves_manifest_untouched(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    manifest_path = _build_repo(repo_root)

    before_bytes = manifest_path.read_bytes()
    before_mtime = manifest_path.stat().st_mtime_ns
    before_tree = _snapshot(repo_root)

    provenance_checker.check_provenance("comp-foo", "sha256:abc", {}, repo_root)
    provenance_checker.check_provenance("comp-foo", "sha256:0123", {}, repo_root)

    assert manifest_path.read_bytes() == before_bytes
    assert manifest_path.stat().st_mtime_ns == before_mtime
    assert _snapshot(repo_root) == before_tree