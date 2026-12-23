# hotdocs-criterion: sha256:53b4be6ad8f561b8e77193f04d030832edbaea4318e12d28568d38bd48ab26ff
"""AC-PROVCHECK-006: check_provenance is read-only (R-PROVCHECK-004).

Given gen/foo/.provenance.json exists, when check_provenance is called for
comp-foo, on either a hit or a miss, then the file's content and mtime are
unchanged and no other file is written.
"""

import hashlib
import json
import os
from pathlib import Path

import provenance_checker


SPEC_HASH = "sha256:" + "1" * 64
OTHER_SPEC_HASH = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64
FIXED_MTIME_NS = 1_600_000_000_000_000_000


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_python_adapter(repo_root):
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    path.parent.mkdir(parents=True, exist_ok=True)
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
    path.write_text(source, encoding="utf-8")
    return path


def write_component_md(repo_root):
    path = repo_root / "specs" / "components" / "foo" / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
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
    return path


def build_manifest(python_entry):
    return {
        "spec_bundle_hash": SPEC_HASH,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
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
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
    }


def snapshot(repo_root):
    result = {}
    for dirpath, dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            full = Path(dirpath) / name
            rel = full.relative_to(repo_root).as_posix()
            st = full.stat()
            result[rel] = (full.read_bytes(), st.st_mtime_ns)
    return result


def build_repo(repo_root):
    adapter = write_python_adapter(repo_root)
    write_component_md(repo_root)
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest_bytes = (json.dumps(build_manifest(python_entry), indent=2) + "\n").encode("utf-8")
    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    for path in (gen_manifest, ver_manifest):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(manifest_bytes)

    # Pin every planted file's mtime to a fixed past value, so any rewrite,
    # even one with identical bytes, shows as a changed mtime.
    for dirpath, dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            os.utime(Path(dirpath) / name, ns=(FIXED_MTIME_NS, FIXED_MTIME_NS))
    return gen_manifest, ver_manifest, manifest_bytes


def assert_unchanged(before, repo_root, gen_manifest, manifest_bytes):
    after = snapshot(repo_root)

    # The manifest itself: content and mtime unchanged.
    assert gen_manifest.is_file()
    assert gen_manifest.read_bytes() == manifest_bytes
    assert gen_manifest.stat().st_mtime_ns == FIXED_MTIME_NS

    # No other file written, modified or deleted anywhere under repo_root.
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    assert added == [], "files written: " + repr(added)
    assert removed == [], "files deleted: " + repr(removed)
    changed = sorted(p for p in before if before[p] != after[p])
    assert changed == [], "files modified: " + repr(changed)


def test_check_provenance_is_read_only_on_hit_and_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    gen_manifest, ver_manifest, manifest_bytes = build_repo(repo_root)

    before = snapshot(repo_root)
    assert ".provenance.json" in Path(gen_manifest).name
    assert "gen/foo/.provenance.json" in before

    # A hit: the key matches the manifest exactly.
    hit_result = provenance_checker.check_provenance(
        "comp-foo", SPEC_HASH, {}, repo_root
    )
    assert field(hit_result, "hit") is True, (
        "expected a hit, got reason " + repr(field(hit_result, "reason"))
    )
    assert_unchanged(before, repo_root, gen_manifest, manifest_bytes)

    # A miss: a different spec_bundle_hash.
    miss_result = provenance_checker.check_provenance(
        "comp-foo", OTHER_SPEC_HASH, {}, repo_root
    )
    assert field(miss_result, "hit") is False
    assert_unchanged(before, repo_root, gen_manifest, manifest_bytes)

    # The verification copy is untouched as well.
    assert ver_manifest.read_bytes() == manifest_bytes
    assert ver_manifest.stat().st_mtime_ns == FIXED_MTIME_NS