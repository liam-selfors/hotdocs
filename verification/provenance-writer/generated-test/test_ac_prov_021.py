# hotdocs-criterion: sha256:e295a681c5eb98fcf647c9406279296bf25a887fb0ac2dc9b69d6795d8a1f42e
"""AC-PROV-021 (covers R-PROV-010): both manifest copies are overwritten
with exactly the new manifest; the sealed manifest is overwritten in place
with no second file; a null report is written as null when there is no
candidate, and is a MissingInputError, writing nothing, when there is one."""

import json
import re
from pathlib import Path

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
    "depends_on",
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def stale_text(extra):
    # Deliberately far longer than any new manifest, so a write that does
    # not replace the whole file leaves unparseable or stale bytes behind.
    doc = {"stale": True, "padding": "z" * 20000}
    doc.update(extra)
    return json.dumps(doc, indent=2) + "\n"


def all_files(root):
    return sorted(
        p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file()
    )


def asset_entry():
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "c" * 64,
        "versions": {"python": "3.12.4"},
        "lockfile_sha256": None,
    }


def report(overall="pass"):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass", "R-FOO-003": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": [],
        "assets": [asset_entry()],
        "drivers": [],
        "overall": overall,
    }


def provenance_inputs(files, verification_report, attempts=1):
    return {
        "component_id": "comp-foo",
        "generation_result": {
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
        },
        "verification_report": verification_report,
        "license_scan_result": {"component_id": "comp-foo", "evaluated": False},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": []},
        "provenance_hit": False,
        "attempts": attempts,
        "gate_versions": {"generator": "generator@3.2.0", "compiler": "1.0.0"},
    }


def read_both(repo_root):
    gen_path = repo_root / "gen" / "foo" / ".provenance.json"
    ver_path = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    gen_bytes = gen_path.read_bytes()
    ver_bytes = ver_path.read_bytes()
    assert gen_bytes == ver_bytes
    return json.loads(gen_bytes.decode("utf-8")), json.loads(ver_bytes.decode("utf-8"))


def test_stale_provenance_copies_are_replaced_by_exactly_the_new_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    (repo_root / "gen" / "foo").mkdir(parents=True)
    (repo_root / "verification" / "foo").mkdir(parents=True)
    (repo_root / "gen" / "foo" / ".provenance.json").write_text(
        stale_text({"attempts": 99, "verification_run_id": "foo-attempt-99", "copy": "gen"}),
        encoding="utf-8",
    )
    (repo_root / "verification" / "foo" / ".provenance.json").write_text(
        stale_text({"attempts": 77, "verification_run_id": "foo-attempt-77", "copy": "verification"}),
        encoding="utf-8",
    )

    rep = report()
    provenance_writer.write_provenance(
        "comp-foo", provenance_inputs({"foo.py": "x = 1\n"}, rep, attempts=3), repo_root
    )

    gen_manifest, ver_manifest = read_both(repo_root)
    assert gen_manifest == ver_manifest
    for manifest in (gen_manifest, ver_manifest):
        assert set(manifest.keys()) == MANIFEST_KEYS
        assert "stale" not in manifest
        assert "padding" not in manifest
        assert "copy" not in manifest
        assert manifest["attempts"] == 3
        assert manifest["verification_run_id"] == "foo-attempt-3"
        assert manifest["provenance_hit"] is False
        assert manifest["gate_versions"] == {"generator": "generator@3.2.0", "compiler": "1.0.0"}
        assert manifest["spec_bundle_hash"] == "sha256:" + "a" * 64
        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v12"
        assert manifest["retry_feedback"] == ["R-FOO-003"]
        assert manifest["verification_report"] == rep
        assert manifest["license_scan"] == {"component_id": "comp-foo", "evaluated": False}
        assert manifest["secret_scan"] == {"scope": "full", "flagged": False, "matches": []}
        assert manifest["assets"] == [asset_entry()]
        assert manifest["drivers"] == []
        assert manifest["depends_on"] == []
        assert isinstance(manifest["generated_at"], str)
        assert TIMESTAMP.match(manifest["generated_at"])


def test_stale_sealed_provenance_is_replaced_in_place_with_no_second_file(tmp_path):
    repo_root = tmp_path / "repo"
    sealed_dir = repo_root / "pipeline" / "foo"
    sealed_dir.mkdir(parents=True)
    sealed_path = sealed_dir / ".sealed-provenance.json"
    sealed_path.write_text(
        stale_text(
            {
                "kind": "sealed-provenance",
                "version": 1,
                "component_id": "comp-foo",
                "owners": ["old-team"],
                "source_path": "pipeline/foo/",
                "source_hash": "sha256:" + "0" * 64,
                "verifier_version": "verifier-orchestrator@1.0.0",
                "characterization": {"overall": "fail", "criteria_passed": 0, "criteria_total": 9},
                "written_at": "2020-01-01T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    before = all_files(repo_root)
    assert before == ["pipeline/foo/.sealed-provenance.json"]

    inputs = {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "b" * 64,
        "verifier_version": "verifier-orchestrator@5.0.0",
        "verification_report": report("pass"),
    }
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)

    assert all_files(repo_root) == ["pipeline/foo/.sealed-provenance.json"]

    manifest = json.loads(sealed_path.read_bytes().decode("utf-8"))
    assert set(manifest.keys()) == SEALED_KEYS
    assert manifest["kind"] == "sealed-provenance"
    assert manifest["version"] == 1 and manifest["version"] is not True
    assert manifest["component_id"] == "comp-foo"
    assert manifest["owners"] == ["pipeline-team"]
    assert manifest["source_path"] == "pipeline/foo/"
    assert manifest["source_hash"] == "sha256:" + "b" * 64
    assert manifest["verifier_version"] == "verifier-orchestrator@5.0.0"
    assert manifest["characterization"] == {
        "overall": "pass",
        "criteria_passed": 3,
        "criteria_total": 3,
    }
    assert isinstance(manifest["written_at"], str)
    assert TIMESTAMP.match(manifest["written_at"])
    assert manifest["written_at"] != "2020-01-01T00:00:00Z"


@pytest.mark.parametrize("files", [{}, None], ids=["files-empty", "files-none"])
def test_no_candidate_and_null_report_writes_null_verification_report(tmp_path, files):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        "comp-foo", provenance_inputs(files, None, attempts=1), repo_root
    )

    gen_manifest, ver_manifest = read_both(repo_root)
    assert gen_manifest == ver_manifest
    for manifest in (gen_manifest, ver_manifest):
        assert set(manifest.keys()) == MANIFEST_KEYS
        assert manifest["verification_report"] is None
        assert manifest["assets"] == []
        assert manifest["verification_run_id"] == "foo-attempt-1"


def test_candidate_with_null_report_raises_missing_input_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance(
            "comp-foo", provenance_inputs({"foo.py": "x = 1\n"}, None, attempts=1), repo_root
        )

    assert not (repo_root / "gen" / "foo" / ".provenance.json").exists()
    assert not (repo_root / "verification" / "foo" / ".provenance.json").exists()
    assert all_files(repo_root) == []