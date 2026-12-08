# hotdocs-criterion: sha256:875af20e06208a039fe3bcdf63418cef3f34bbd16cc75f17ac5a3b2990ee953c
import json
import re
from pathlib import Path

import pytest

import provenance_writer


MANIFEST_KEYS = [
    "spec_bundle_hash",
    "spec_bundle_parts",
    "model_pin",
    "prompt_version",
    "retry_feedback",
    "generation",
    "attempts",
    "attempt_history",
    "pipeline_version",
    "gate_versions",
    "provenance_hit",
    "generated_at",
    "verification_run_id",
    "verification_report",
    "license_scan",
    "secret_scan",
    "assets",
    "drivers",
]

SEALED_KEYS = {
    "kind",
    "version",
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "characterization",
    "written_at",
}

TS_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def all_files(root):
    return sorted(
        str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file()
    )


def generation_result(files):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": files,
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-003"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "b" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }


def license_scan_result():
    return {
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


def secret_scan_result():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def provenance_inputs(files, report, attempts=3):
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result(files),
        "verification_report": report,
        "license_scan_result": license_scan_result(),
        "secret_scan_result": secret_scan_result(),
        "provenance_hit": False,
        "attempts": attempts,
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
        "gate_versions": {"compiler": "9.9.9", "license_scanner": "k-gram@2.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "c" * 64, "dependency_code": "sha256:" + "d" * 64},
    }


def stale_manifest_text():
    stale = {key: "STALE" for key in MANIFEST_KEYS}
    stale["stale_marker"] = "x" * 5000
    stale["attempts"] = 99
    stale["verification_run_id"] = "foo-attempt-99"
    return json.dumps(stale, indent=2) + "\n" + (" " * 2000) + "\n"


def test_existing_stale_provenance_files_are_replaced_with_identical_new_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    gen_file = repo_root / "gen" / "foo" / ".provenance.json"
    ver_file = repo_root / "verification" / "foo" / ".provenance.json"
    gen_file.parent.mkdir(parents=True)
    ver_file.parent.mkdir(parents=True)
    stale = stale_manifest_text()
    gen_file.write_text(stale, encoding="utf-8")
    ver_file.write_text(stale + "differs\n", encoding="utf-8")

    inputs = provenance_inputs({"foo.py": "x = 1\n"}, verification_report(), attempts=3)
    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_bytes = gen_file.read_bytes()
    ver_bytes = ver_file.read_bytes()
    assert gen_bytes == ver_bytes
    assert b"STALE" not in gen_bytes
    assert b"stale_marker" not in gen_bytes

    for raw in (gen_bytes, ver_bytes):
        manifest = json.loads(raw.decode("utf-8"))
        assert isinstance(manifest, dict)
        assert set(manifest.keys()) == set(MANIFEST_KEYS)
        assert manifest["attempts"] == 3
        assert manifest["verification_run_id"] == "foo-attempt-3"
        assert manifest["provenance_hit"] is False
        assert manifest["gate_versions"] == {"compiler": "9.9.9", "license_scanner": "k-gram@2.0.0"}
        assert manifest["verification_report"] == verification_report()
        assert manifest["license_scan"] == license_scan_result()
        assert manifest["secret_scan"] == secret_scan_result()
        assert manifest["assets"] == verification_report()["assets"]
        assert manifest["spec_bundle_hash"] == "sha256:" + "a" * 64
        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v12"
        assert manifest["retry_feedback"] == ["R-FOO-003"]
        assert isinstance(manifest["generated_at"], str)
        assert TS_RE.match(manifest["generated_at"])


def test_existing_stale_sealed_provenance_is_replaced_and_no_second_file_created(tmp_path):
    repo_root = tmp_path / "repo"
    sealed_file = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    sealed_file.parent.mkdir(parents=True)
    stale = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["old-team", "another-old-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "f" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "fail", "criteria_passed": 0, "criteria_total": 7},
        "written_at": "2020-01-01T00:00:00Z",
        "stale_marker": "y" * 5000,
    }
    sealed_file.write_text(json.dumps(stale, indent=2) + "\n" + (" " * 2000) + "\n", encoding="utf-8")
    (repo_root / "pipeline" / "foo" / "foo.py").write_text("x = 1\n", encoding="utf-8")

    before = all_files(repo_root)

    inputs = {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "0" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": verification_report(),
    }
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)

    after = all_files(repo_root)
    assert after == before

    raw = sealed_file.read_bytes()
    assert b"stale_marker" not in raw
    assert b"old-team" not in raw
    manifest = json.loads(raw.decode("utf-8"))
    assert isinstance(manifest, dict)
    assert set(manifest.keys()) == SEALED_KEYS
    assert manifest["kind"] == "sealed-provenance"
    assert manifest["version"] == 1 and manifest["version"] is not True
    assert manifest["component_id"] == "comp-foo"
    assert manifest["owners"] == ["pipeline-team"]
    assert manifest["source_path"] == "pipeline/foo/"
    assert manifest["source_hash"] == "sha256:" + "0" * 64
    assert manifest["verifier_version"] == "verifier-orchestrator@2.0.0"
    assert manifest["characterization"] == {
        "overall": "pass",
        "criteria_passed": 2,
        "criteria_total": 2,
    }
    assert isinstance(manifest["written_at"], str)
    assert TS_RE.match(manifest["written_at"])
    assert manifest["written_at"] != "2020-01-01T00:00:00Z"


@pytest.mark.parametrize("files", [{}, None])
def test_no_candidate_and_no_report_writes_null_verification_report(tmp_path, files):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    inputs = provenance_inputs(files, None, attempts=1)
    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_file = repo_root / "gen" / "foo" / ".provenance.json"
    ver_file = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_file.is_file()
    assert ver_file.is_file()
    gen_bytes = gen_file.read_bytes()
    assert gen_bytes == ver_file.read_bytes()

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert set(manifest.keys()) == set(MANIFEST_KEYS)
    assert "verification_report" in manifest
    assert manifest["verification_report"] is None
    assert manifest["assets"] == []
    assert manifest["verification_run_id"] == "foo-attempt-1"


def test_candidate_files_without_report_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    inputs = provenance_inputs({"foo.py": "x = 1\n"}, None, attempts=2)
    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    assert all_files(repo_root) == []
    assert not (repo_root / "gen" / "foo" / ".provenance.json").exists()
    assert not (repo_root / "verification" / "foo" / ".provenance.json").exists()