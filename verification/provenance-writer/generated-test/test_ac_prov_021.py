# hotdocs-criterion: sha256:5b887da0e2d8a7eb63c9234ca44e9264abf60e5854776e11144c34b232f445cd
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
    "indirect_code",
    "testing_hash",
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

TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _stale_text():
    # Much longer than any new manifest, so a write that does not replace
    # the whole file leaves trailing stale bytes and invalid JSON behind.
    stale = {
        "stale": True,
        "attempts": 99,
        "verification_run_id": "foo-attempt-99",
        "padding": "x" * 200000,
    }
    return json.dumps(stale, indent=2) + "\n"


def _all_files(root):
    return sorted(
        str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file()
    )


def _base_inputs(files, verification_report):
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": files,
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
        "license_scan_result": {"component_id": "comp-foo", "evaluated": False,
                                "reason": "no-reference-corpus", "marker": "new-license"},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": [],
                               "marker": "new-secret"},
        "provenance_hit": True,
        "attempts": 3,
        "gate_versions": {"compiler": "9.9.9", "license_scanner": "k-gram@2.0.0"},
    }


def _report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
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
        "containment": None,
        "overall": "pass",
    }


def test_write_provenance_replaces_stale_files_with_identical_new_manifest(tmp_path):
    repo_root = tmp_path
    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    gen_manifest.parent.mkdir(parents=True)
    ver_manifest.parent.mkdir(parents=True)
    stale = _stale_text()
    gen_manifest.write_text(stale, encoding="utf-8")
    ver_manifest.write_text(stale, encoding="utf-8")

    report = _report()
    inputs = _base_inputs({"foo.py": "x = 1\n"}, report)

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_bytes = gen_manifest.read_bytes()
    ver_bytes = ver_manifest.read_bytes()
    assert gen_bytes == ver_bytes, "the two manifest copies diverge"
    assert gen_bytes != stale.encode("utf-8")
    assert b"padding" not in gen_bytes
    assert b"stale" not in gen_bytes

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)
    assert set(manifest) == MANIFEST_KEYS
    assert manifest["attempts"] == 3
    assert manifest["verification_run_id"] == "foo-attempt-3"
    assert manifest["provenance_hit"] is True
    assert manifest["gate_versions"] == {"compiler": "9.9.9", "license_scanner": "k-gram@2.0.0"}
    assert manifest["license_scan"] == inputs["license_scan_result"]
    assert manifest["secret_scan"] == inputs["secret_scan_result"]
    assert manifest["verification_report"] == report
    assert manifest["spec_bundle_hash"] == "sha256:" + "b" * 64
    assert manifest["model_pin"] == "claude-sonnet-5"
    assert TIMESTAMP_RE.match(manifest["generated_at"])


def test_write_sealed_provenance_replaces_stale_file_and_creates_no_second(tmp_path):
    repo_root = tmp_path
    sealed = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    sealed.parent.mkdir(parents=True)
    stale = _stale_text()
    sealed.write_text(stale, encoding="utf-8")
    files_before = _all_files(repo_root)

    source_hash = "sha256:" + "a" * 64
    inputs = {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": source_hash,
        "verifier_version": "verifier-orchestrator@5.0.0",
        "verification_report": {
            "component_id": "comp-foo",
            "criteria": [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
                {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
            ],
            "overall": "pass",
        },
    }

    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)

    files_after = _all_files(repo_root)
    assert files_after == files_before, "a second file was created: " + repr(files_after)

    raw = sealed.read_bytes()
    assert raw != stale.encode("utf-8")
    assert b"padding" not in raw
    doc = json.loads(raw.decode("utf-8"))
    assert isinstance(doc, dict)
    assert set(doc) == SEALED_KEYS
    assert doc["kind"] == "sealed-provenance"
    assert doc["version"] == 1 and doc["version"] is not True
    assert doc["component_id"] == "comp-foo"
    assert doc["owners"] == ["pipeline-team"]
    assert doc["source_path"] == "pipeline/foo/"
    assert doc["source_hash"] == source_hash
    assert doc["verifier_version"] == "verifier-orchestrator@5.0.0"
    assert doc["characterization"] == {"overall": "pass", "criteria_passed": 2, "criteria_total": 2}
    assert TIMESTAMP_RE.match(doc["written_at"])


@pytest.mark.parametrize("files", [{}, None])
def test_no_candidate_and_no_report_writes_null_verification_report(tmp_path, files):
    repo_root = tmp_path
    inputs = _base_inputs(files, None)

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    gen_manifest = repo_root / "gen" / "foo" / ".provenance.json"
    ver_manifest = repo_root / "verification" / "foo" / ".provenance.json"
    assert gen_manifest.is_file()
    assert ver_manifest.is_file()
    assert gen_manifest.read_bytes() == ver_manifest.read_bytes()
    manifest = json.loads(gen_manifest.read_text(encoding="utf-8"))
    assert "verification_report" in manifest
    assert manifest["verification_report"] is None
    assert manifest["assets"] == []


def test_candidate_without_report_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path
    inputs = _base_inputs({"foo.py": "x = 1\n"}, None)

    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    assert not (repo_root / "gen" / "foo" / ".provenance.json").exists()
    assert not (repo_root / "verification" / "foo" / ".provenance.json").exists()
    assert _all_files(repo_root) == []