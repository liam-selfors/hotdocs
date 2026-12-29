# hotdocs-criterion: sha256:a4a12548facfe347e50411aed5db9f68449ff3b74493310a9805e1ade284a661
import hashlib
import json
import os
from pathlib import Path

import pytest

import provenance_checker


FIXED_MTIME_NS = 1_600_000_000 * 1_000_000_000
PK = "sha256:" + "a" * 64
HASH_HIT = "sha256:" + "c" * 64
HASH_MISS = "sha256:" + "d" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def python_adapter_source():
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


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def license_scan():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_scan():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def build_repo(repo_root):
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(python_adapter_source())
    pa = sha256_of(adapter.read_bytes())

    component_md = repo_root / "specs" / "components" / "foo" / "component.md"
    component_md.parent.mkdir(parents=True)
    component_md.write_text(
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

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest = {
        "spec_bundle_hash": HASH_HIT,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": [p_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    data = json.dumps(manifest, indent=2).encode("utf-8")
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    # Pin every file's mtime to a fixed past value so any rewrite shows.
    for dirpath, _dirnames, filenames in os.walk(repo_root):
        for name in filenames:
            os.utime(os.path.join(dirpath, name), ns=(FIXED_MTIME_NS, FIXED_MTIME_NS))


def snapshot(repo_root):
    files = {}
    dirs = set()
    for dirpath, dirnames, filenames in os.walk(repo_root):
        rel_dir = os.path.relpath(dirpath, repo_root)
        dirs.add(rel_dir)
        for name in filenames:
            full = os.path.join(dirpath, name)
            st = os.stat(full)
            with open(full, "rb") as fh:
                content = fh.read()
            files[os.path.relpath(full, repo_root)] = (content, st.st_mtime_ns)
    return files, dirs


@pytest.mark.parametrize("case", ["hit", "miss"])
def test_check_provenance_writes_nothing(tmp_path, case):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    manifest_path = repo_root / "gen" / "foo" / ".provenance.json"
    before_content = manifest_path.read_bytes()
    before_mtime = manifest_path.stat().st_mtime_ns
    before_files, before_dirs = snapshot(repo_root)

    spec_hash = HASH_HIT if case == "hit" else HASH_MISS
    result = provenance_checker.check_provenance("comp-foo", spec_hash, {}, repo_root)

    if case == "hit":
        assert field(result, "hit") is True, field(result, "reason")
    else:
        assert field(result, "hit") is False

    assert manifest_path.read_bytes() == before_content
    assert manifest_path.stat().st_mtime_ns == before_mtime

    after_files, after_dirs = snapshot(repo_root)
    assert sorted(after_files) == sorted(before_files)
    assert after_dirs == before_dirs
    for rel, (content, mtime) in before_files.items():
        assert after_files[rel][0] == content, rel
        assert after_files[rel][1] == mtime, rel