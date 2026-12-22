# hotdocs-criterion: sha256:09a827e1250bd30e5ffce665b8d0e1fb0a5d71b23c4fcfaf95c2866fd1e9e9c0
"""AC-PROV-021 (covers R-PROV-010): both manifest copies are overwritten with
exactly the new manifest, the sealed manifest is overwritten in place, a
never-verified component gets a null verification_report, and a missing
report alongside non-empty files raises MissingInputError and writes nothing."""

import json
import re

import pytest

import provenance_writer


MANIFEST_KEYS = {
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
    "code_files",
}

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

TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def all_files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def license_result():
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


def secret_result():
    return {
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


def new_inputs(files=None, verification_report=None):
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "c" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {} if files is None else files,
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": verification_report,
        "license_scan_result": license_result(),
        "secret_scan_result": secret_result(),
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [],
        "gate_versions": {"compiler": "2.0.0"},
    }


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def test_both_stale_manifests_hold_exactly_the_new_manifest(tmp_path):
    gen_file = tmp_path / "gen" / "foo" / ".provenance.json"
    ver_file = tmp_path / "verification" / "foo" / ".provenance.json"
    gen_file.parent.mkdir(parents=True)
    ver_file.parent.mkdir(parents=True)
    gen_file.write_text(json.dumps({"stale": "gen-old", "attempts": 99}) + "\n" + "x" * 5000)
    ver_file.write_text(json.dumps({"stale": "ver-old", "attempts": 77, "extra": [1, 2, 3]}))

    provenance_writer.write_provenance("comp-foo", new_inputs(), tmp_path)

    gen_bytes = gen_file.read_bytes()
    ver_bytes = ver_file.read_bytes()
    assert gen_bytes == ver_bytes
    assert b"stale" not in gen_bytes
    assert b"gen-old" not in gen_bytes
    assert b"ver-old" not in ver_bytes

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)
    assert set(manifest) == MANIFEST_KEYS
    assert manifest["attempts"] == 3
    assert manifest["verification_run_id"] == "foo-attempt-3"
    assert manifest["provenance_hit"] is True
    assert manifest["gate_versions"] == {"compiler": "2.0.0"}
    assert manifest["spec_bundle_hash"] == "sha256:" + "c" * 64
    assert manifest["model_pin"] == "claude-sonnet-5"
    assert manifest["prompt_version"] == "v12"
    assert manifest["retry_feedback"] is None
    assert manifest["attempt_history"] == []
    assert manifest["verification_report"] is None
    assert manifest["license_scan"] == license_result()
    assert manifest["secret_scan"] == secret_result()
    assert manifest["assets"] == []
    assert TIMESTAMP.match(manifest["generated_at"])


def test_stale_sealed_manifest_is_overwritten_and_no_second_file_created(tmp_path):
    sealed_dir = tmp_path / "pipeline" / "foo"
    sealed_dir.mkdir(parents=True)
    sealed_file = sealed_dir / ".sealed-provenance.json"
    stale = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["old-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "b" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "fail", "criteria_passed": 0, "criteria_total": 4},
        "written_at": "2020-01-01T00:00:00Z",
        "stale_marker": "old",
    }
    sealed_file.write_text(json.dumps(stale))
    before = all_files(tmp_path)

    inputs = {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "a" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": verification_report(),
    }
    provenance_writer.write_sealed_provenance("comp-foo", inputs, tmp_path)

    assert all_files(tmp_path) == before

    manifest = json.loads(sealed_file.read_text(encoding="utf-8"))
    assert set(manifest) == SEALED_KEYS
    written_at = manifest.pop("written_at")
    assert isinstance(written_at, str) and TIMESTAMP.match(written_at)
    assert written_at != "2020-01-01T00:00:00Z"
    assert manifest == {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "a" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 2, "criteria_total": 2},
    }


@pytest.mark.parametrize("files", [{}, None])
def test_no_files_and_no_report_writes_null_report(tmp_path, files):
    inputs = new_inputs()
    inputs["generation_result"]["files"] = files

    provenance_writer.write_provenance("comp-foo", inputs, tmp_path)

    gen_file = tmp_path / "gen" / "foo" / ".provenance.json"
    ver_file = tmp_path / "verification" / "foo" / ".provenance.json"
    assert gen_file.read_bytes() == ver_file.read_bytes()
    manifest = json.loads(gen_file.read_text(encoding="utf-8"))
    assert set(manifest) == MANIFEST_KEYS
    assert "verification_report" in manifest
    assert manifest["verification_report"] is None


def test_files_without_report_raises_and_writes_nothing(tmp_path):
    inputs = new_inputs(files={"foo.py": "x = 1\n"}, verification_report=None)

    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance("comp-foo", inputs, tmp_path)

    assert not (tmp_path / "gen" / "foo" / ".provenance.json").exists()
    assert not (tmp_path / "verification" / "foo" / ".provenance.json").exists()
    assert all_files(tmp_path) == []