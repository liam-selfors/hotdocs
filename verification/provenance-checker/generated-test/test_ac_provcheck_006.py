# hotdocs-criterion: sha256:e3c98cb6179adfe4d4f1bf932a622cbb7de720fd9ea2b4a7819920ccdcce623c
"""AC-PROVCHECK-006: check_provenance is read-only (R-PROVCHECK-004).

Given gen/foo/.provenance.json exists, when check_provenance is called for
comp-foo, on either a hit or a miss, then the file's content and mtime are
unchanged and no other file is written under repo_root.
"""

import hashlib
import json
import os
from pathlib import Path

import pytest

import provenance_checker


SPEC_BUNDLE_HASH = "sha256:abc"
OTHER_HASH = "sha256:def"
PK = "sha256:" + "a" * 64
FIXED_MTIME = 1_600_000_000


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def _build_repo(repo_root: Path):
    # Fake python adapter (test spec: every criterion plants it).
    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    kind_py = kind_dir / "kind_python.py"
    kind_py.write_text(_kind_python_source(), encoding="utf-8")
    pa = "sha256:" + hashlib.sha256(kind_py.read_bytes()).hexdigest()

    # comp-foo's component.md: no assets line, not sealed.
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
        "# Foo\n",
        encoding="utf-8",
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / "foo.py").write_text("X = 1\n", encoding="utf-8")

    manifest = {
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
    }
    manifest_path = gen_foo / ".provenance.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Pin every file's mtime to a fixed past time so any rewrite is visible.
    for dirpath, _dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            os.utime(os.path.join(dirpath, name), (FIXED_MTIME, FIXED_MTIME))

    return manifest_path


def _snapshot(repo_root: Path):
    files = {}
    dirs = set()
    for dirpath, dirnames, filenames in os.walk(repo_root):
        # Interpreter bytecode caches are not files the component writes.
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        rel_dir = os.path.relpath(dirpath, repo_root)
        dirs.add(rel_dir)
        for name in filenames:
            full = os.path.join(dirpath, name)
            st = os.stat(full)
            with open(full, "rb") as fh:
                content = fh.read()
            files[os.path.relpath(full, repo_root)] = (content, st.st_mtime_ns)
    return files, dirs


@pytest.mark.parametrize(
    "passed_hash, expect_hit",
    [(SPEC_BUNDLE_HASH, True), (OTHER_HASH, False)],
    ids=["hit", "miss"],
)
def test_check_provenance_is_read_only(tmp_path, passed_hash, expect_hit):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    manifest_path = _build_repo(repo_root)

    manifest_bytes_before = manifest_path.read_bytes()
    manifest_mtime_before = os.stat(manifest_path).st_mtime_ns
    files_before, dirs_before = _snapshot(repo_root)

    result = provenance_checker.check_provenance(
        "comp-foo", passed_hash, {}, repo_root
    )

    # The scenario actually exercised a hit or a miss, as intended.
    assert field(result, "hit") is expect_hit

    # The manifest's content and mtime are unchanged.
    assert manifest_path.is_file()
    assert manifest_path.read_bytes() == manifest_bytes_before
    assert os.stat(manifest_path).st_mtime_ns == manifest_mtime_before

    # No other file under repo_root was written, modified, created or deleted.
    files_after, dirs_after = _snapshot(repo_root)
    assert set(files_after) == set(files_before), (
        "files added: %r, removed: %r"
        % (
            sorted(set(files_after) - set(files_before)),
            sorted(set(files_before) - set(files_after)),
        )
    )
    for rel, (content, mtime) in files_before.items():
        after_content, after_mtime = files_after[rel]
        assert after_content == content, "content changed: " + rel
        assert after_mtime == mtime, "mtime changed: " + rel
    assert dirs_after == dirs_before, (
        "directories added: %r" % sorted(dirs_after - dirs_before)
    )