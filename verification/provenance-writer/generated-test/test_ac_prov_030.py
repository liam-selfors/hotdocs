# hotdocs-criterion: sha256:24d800bf0104970e6ebea29c88188b1042af596a4bdb02b8ccda75c57c790490
import hashlib
import json
from pathlib import Path

import provenance_writer


def h(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def build_repo(repo_root):
    write_bytes(repo_root / "gen" / "foo" / "foo.py", b"x = 1\n")
    write_bytes(repo_root / "gen" / "foo" / "static" / "a.js", b"a\n")
    write_bytes(repo_root / "gen" / "foo" / "__pycache__" / "foo.cpython-314.pyc", b"\x00")
    write_bytes(repo_root / "gen" / "foo" / ".overrides.json", b"[]")
    write_bytes(repo_root / "gen" / "foo" / ".provenance.json", b"{}")
    write_bytes(
        repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py",
        b"def test(): pass\n",
    )
    write_bytes(repo_root / "verification" / "foo" / "conftest.py", b"")
    write_bytes(repo_root / "verification" / "foo" / ".provenance.json", b"{}")


def expected_dict():
    return {
        "gen/foo/foo.py": h(b"x = 1\n"),
        "gen/foo/static/a.js": h(b"a\n"),
        "verification/foo/generated-test/test_ac_foo_001.py": h(b"def test(): pass\n"),
    }


def read_files(repo_root):
    return {
        "gen/foo/foo.py": (repo_root / "gen" / "foo" / "foo.py").read_bytes(),
        "gen/foo/static/a.js": (repo_root / "gen" / "foo" / "static" / "a.js").read_bytes(),
        "verification/foo/generated-test/test_ac_foo_001.py": (
            repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_001.py"
        ).read_bytes(),
    }


def complete_inputs():
    hash_a = "sha256:" + "a" * 64
    hash_b = "sha256:" + "b" * 64
    hash_c = "sha256:" + "c" * 64
    hash_d = "sha256:" + "d" * 64
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": hash_a,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "x = 1\n", "static/a.js": "a\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": {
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
            "containment": None,
            "overall": "pass",
        },
        "license_scan_result": {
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
        },
        "secret_scan_result": {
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
        },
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
        "spec_bundle_parts": {"spec": hash_b, "dependency_code": hash_c},
        "indirect_code": {"ledger-modeler": hash_d},
        "testing_hash": hash_a,
    }


def test_code_files_returns_sorted_hashes_of_code_and_generated_tests(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    result = provenance_writer.code_files("comp-foo", repo_root)
    expected = expected_dict()
    assert dict(result) == expected
    assert list(result.keys()) == list(expected.keys())


def test_code_files_missing_component_is_empty(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    result = provenance_writer.code_files("comp-bar", repo_root)
    assert dict(result) == {}


def test_write_provenance_records_code_files_and_leaves_files_unchanged(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    before = read_files(repo_root)

    provenance_writer.write_provenance("comp-foo", complete_inputs(), repo_root)

    expected = expected_dict()
    for manifest_path in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["code_files"] == expected

    after = read_files(repo_root)
    assert after == before
    assert dict(provenance_writer.code_files("comp-foo", repo_root)) == expected