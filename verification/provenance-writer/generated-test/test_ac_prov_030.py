# hotdocs-criterion: sha256:65a3983c4e613bbbc8686c2d5c57b72245db1d7ef5a6e6214559b1e9047e51ae
import hashlib
import json
from pathlib import Path

import provenance_writer


def h(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FILES = {
    "gen/foo/foo.py": b"x = 1\n",
    "gen/foo/static/a.js": b"a\n",
    "gen/foo/__pycache__/foo.cpython-314.pyc": b"\x00",
    "gen/foo/.overrides.json": b"[]",
    "gen/foo/.provenance.json": b"{}",
    "verification/foo/generated-test/test_ac_foo_001.py": b"def test(): pass\n",
    "verification/foo/conftest.py": b"",
    "verification/foo/.provenance.json": b"{}",
}

READ_PATHS = [
    "gen/foo/foo.py",
    "gen/foo/static/a.js",
    "verification/foo/generated-test/test_ac_foo_001.py",
]


def build_repo(repo_root):
    for rel, data in FILES.items():
        p = repo_root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def snapshot(repo_root):
    out = {}
    for p in sorted(repo_root.rglob("*")):
        if p.is_file():
            out[p.relative_to(repo_root).as_posix()] = p.read_bytes()
    return out


def expected_dict():
    return {
        "gen/foo/foo.py": h(b"x = 1\n"),
        "gen/foo/static/a.js": h(b"a\n"),
        "verification/foo/generated-test/test_ac_foo_001.py": h(b"def test(): pass\n"),
    }


def complete_inputs():
    hash_a = "sha256:" + "a" * 64
    hash_b = "sha256:" + "b" * 64
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": hash_a,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 1,
        "mutation_killed": 1,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }
    license_scan_result = {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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
    secret_scan_result = {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": hash_a, "dependency_code": hash_b},
    }


def test_code_files_for_foo_returns_exact_sorted_dict(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    before = snapshot(repo_root)

    result = provenance_writer.code_files("comp-foo", repo_root)

    expected = expected_dict()
    assert dict(result) == expected
    assert list(result.keys()) == list(expected.keys())
    # code_files writes nothing
    assert snapshot(repo_root) == before


def test_code_files_for_missing_component_returns_empty(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    before = snapshot(repo_root)

    result = provenance_writer.code_files("comp-bar", repo_root)

    assert dict(result) == {}
    assert snapshot(repo_root) == before


def test_write_provenance_records_code_files_in_both_manifests(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    read_before = {rel: (repo_root / rel).read_bytes() for rel in READ_PATHS}

    provenance_writer.write_provenance("comp-foo", complete_inputs(), repo_root)

    expected = expected_dict()
    for manifest_path in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert isinstance(manifest, dict)
        assert manifest["code_files"] == expected
        assert list(manifest["code_files"].keys()) == list(expected.keys())

    for rel, data in read_before.items():
        assert (repo_root / rel).read_bytes() == data