# hotdocs-criterion: sha256:dd3dd7eaaac9475b6fc7ff3c596325fca5f593243dee59acd7655b44566e600b
"""AC-PROVCHECK-006 (R-PROVCHECK-004): check_provenance is read-only.

Given gen/foo/.provenance.json exists
When check_provenance is called for comp-foo, on either a hit or a miss
Then the file's content and mtime are unchanged and no other file is
  written
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
MANIFEST_HASH = "sha256:abc"
FIXED_MTIME = 1_600_000_000


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _sha256_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_repo(repo_root):
    # The fake `python` adapter every criterion plants (testing spec).
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    adapter_src = (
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
    adapter_path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write_text(adapter_path, adapter_src)
    pa = _sha256_file(adapter_path)

    # comp-foo's component.md: no assets line, not sealed.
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
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    _write_text(repo_root / "specs" / "components" / "foo" / "component.md", component_md)

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    manifest = {
        "spec_bundle_hash": MANIFEST_HASH,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "generator@3.0.0+v11",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }
    data = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    _write_bytes(repo_root / "gen" / "foo" / ".provenance.json", data)
    _write_bytes(repo_root / "verification" / "foo" / ".provenance.json", data)

    # Pin every file's mtime to a fixed past time so any rewrite is visible.
    for p in repo_root.rglob("*"):
        if p.is_file():
            os.utime(p, (FIXED_MTIME, FIXED_MTIME))


def snapshot(root):
    out = {}
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            st = p.stat()
            out[rel.as_posix()] = (p.read_bytes(), st.st_mtime_ns)
    return out


@pytest.mark.parametrize("outcome", ["hit", "miss"])
def test_check_provenance_writes_nothing(tmp_path, monkeypatch, outcome):
    # Python's own bytecode cache is not the component's write; keep it out.
    monkeypatch.setattr(sys, "dont_write_bytecode", True)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    manifest_path = repo_root / "gen" / "foo" / ".provenance.json"
    assert manifest_path.is_file()
    manifest_bytes_before = manifest_path.read_bytes()
    manifest_mtime_before = manifest_path.stat().st_mtime_ns

    before = snapshot(repo_root)

    spec_hash = MANIFEST_HASH if outcome == "hit" else "sha256:def"
    result = provenance_checker.check_provenance(
        "comp-foo", spec_hash, {}, repo_root
    )

    if outcome == "miss":
        assert field(result, "hit") is False

    # The manifest itself: content and mtime unchanged.
    assert manifest_path.is_file()
    assert manifest_path.read_bytes() == manifest_bytes_before
    assert manifest_path.stat().st_mtime_ns == manifest_mtime_before

    after = snapshot(repo_root)

    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    assert added == [], "files written: " + repr(added)
    assert removed == [], "files deleted: " + repr(removed)

    changed = sorted(
        rel for rel in before if before[rel] != after[rel]
    )
    assert changed == [], "files modified: " + repr(changed)