# hotdocs-criterion: sha256:3cdc3cfb6aa4e57f25a6a84c2d3e176762c8af89d6d8718a8e9944ffb961c0e2
"""AC-PROV-021 (covers R-PROV-010).

Both provenance copies are overwritten with exactly the new manifest; the
sealed manifest is overwritten in place with no second file; an empty (or
None) files with a null report gives a manifest whose verification_report
is null; non-empty files with a null report raises MissingInputError and
writes nothing.
"""

import json
import os
import re
from datetime import datetime, timezone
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

TS_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _parse_ts(text):
    assert isinstance(text, str) and TS_RE.match(text), text
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _all_files(root):
    found = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            found.add(Path(dirpath, name).relative_to(root).as_posix())
    return found


def _gen_path(repo_root):
    return repo_root / "gen" / "foo" / ".provenance.json"


def _ver_path(repo_root):
    return repo_root / "verification" / "foo" / ".provenance.json"


ASSET = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:" + "a" * 64,
    "versions": {"python": "3.12.4"},
    "lockfile_sha256": None,
}

ATTEMPT = {
    "number": 1,
    "outcome": "passed",
    "retry_feedback": [],
    "error_category": None,
    "failed_requirements": [],
    "transcript_sha256": None,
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
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a -> b"],
        "assets": [ASSET],
        "drivers": [],
        "overall": "pass",
    }


def _generation_result(files):
    result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:new-bundle-hash",
        "model": "new-model-pin",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": files,
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-001"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    if not files:
        result["model_call_error"] = {"category": "timeout", "message": "no reply"}
    return result


def _license():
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


def _secret():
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


def _inputs(files, report):
    return {
        "component_id": "comp-foo",
        "generation_result": _generation_result(files),
        "verification_report": report,
        "license_scan_result": _license(),
        "secret_scan_result": _secret(),
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [ATTEMPT],
        "gate_versions": {"compiler": "9.9.9-new", "license_scanner": "k-gram@9.9.9"},
        "spec_bundle_parts": {"spec": "sha256:new-spec", "dependency_code": "sha256:new-dep"},
    }


def _stale_manifest():
    return {
        "spec_bundle_hash": "sha256:stale",
        "spec_bundle_parts": None,
        "model_pin": "stale-model",
        "prompt_version": "v0",
        "retry_feedback": None,
        "generation": {"mode": "stale", "generator_version": None, "transcript_sha256": None,
                       "turns": None, "tool_calls": None, "isolation": None},
        "attempts": 99,
        "attempt_history": [],
        "pipeline_version": "stale",
        "gate_versions": {"stale": "0.0.0"},
        "provenance_hit": False,
        "generated_at": "2000-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-99",
        "verification_report": None,
        "license_scan": {},
        "secret_scan": {},
        "assets": [],
        "drivers": [],
        "code_files": {},
        "stale_marker": "x" * 20000,
    }


def test_both_copies_overwritten_with_exactly_the_new_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    gen_file = _gen_path(repo_root)
    ver_file = _ver_path(repo_root)
    gen_file.parent.mkdir(parents=True)
    ver_file.parent.mkdir(parents=True)
    stale = json.dumps(_stale_manifest(), indent=4)
    gen_file.write_text(stale, encoding="utf-8")
    ver_file.write_text(stale + "\n\n", encoding="utf-8")

    report = _report()
    before = _now()
    provenance_writer.write_provenance("comp-foo", _inputs({"foo.py": "x = 1\n"}, report), repo_root)
    after = _now()

    gen_bytes = gen_file.read_bytes()
    ver_bytes = ver_file.read_bytes()
    assert gen_bytes == ver_bytes
    assert b"stale" not in gen_bytes

    for raw in (gen_bytes, ver_bytes):
        manifest = json.loads(raw.decode("utf-8"))
        assert set(manifest) == MANIFEST_KEYS
        assert manifest["spec_bundle_hash"] == "sha256:new-bundle-hash"
        assert manifest["spec_bundle_parts"] == {"spec": "sha256:new-spec", "dependency_code": "sha256:new-dep"}
        assert manifest["model_pin"] == "new-model-pin"
        assert manifest["prompt_version"] == "v12"
        assert manifest["retry_feedback"] == ["R-FOO-001"]
        generation = manifest["generation"]
        assert generation["mode"] == "single"
        assert generation["transcript_sha256"] is None
        assert generation["turns"] == 1
        assert generation["tool_calls"] == 0
        assert generation["isolation"] is None
        assert manifest["attempts"] == 3
        assert manifest["attempt_history"] == [ATTEMPT]
        assert isinstance(manifest["pipeline_version"], str)
        assert manifest["gate_versions"] == {"compiler": "9.9.9-new", "license_scanner": "k-gram@9.9.9"}
        assert manifest["provenance_hit"] is True
        assert before <= _parse_ts(manifest["generated_at"]) <= after
        assert manifest["verification_run_id"] == "foo-attempt-3"
        assert manifest["verification_report"] == report
        assert manifest["license_scan"] == _license()
        assert manifest["secret_scan"] == _secret()
        assert manifest["assets"] == [ASSET]
        assert manifest["drivers"] == []
        assert isinstance(manifest["code_files"], dict)
        assert all(isinstance(v, str) for v in manifest["code_files"].values())


def _sealed_report():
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


def test_sealed_manifest_overwritten_in_place_with_no_second_file(tmp_path):
    repo_root = tmp_path / "repo"
    sealed_file = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    sealed_file.parent.mkdir(parents=True)
    stale = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["stale-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "f" * 64,
        "verifier_version": "verifier-orchestrator@1.0.0",
        "characterization": {"overall": "fail", "criteria_passed": 0, "criteria_total": 7},
        "written_at": "2000-01-01T00:00:00Z",
        "stale_marker": "x" * 20000,
    }
    sealed_file.write_text(json.dumps(stale, indent=4), encoding="utf-8")
    files_before = _all_files(repo_root)

    inputs = {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "0123456789abcdef" * 4,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": _sealed_report(),
    }
    before = _now()
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    after = _now()

    assert _all_files(repo_root) == files_before == {"pipeline/foo/.sealed-provenance.json"}

    raw = sealed_file.read_bytes()
    assert b"stale" not in raw
    manifest = json.loads(raw.decode("utf-8"))
    assert set(manifest) == SEALED_KEYS
    written_at = manifest.pop("written_at")
    assert before <= _parse_ts(written_at) <= after
    assert manifest == {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "0123456789abcdef" * 4,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "characterization": {"overall": "pass", "criteria_passed": 3, "criteria_total": 3},
    }


@pytest.mark.parametrize("files", [{}, None])
def test_no_candidate_and_null_report_writes_null_report(tmp_path, files):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(files, None), repo_root)

    gen_bytes = _gen_path(repo_root).read_bytes()
    ver_bytes = _ver_path(repo_root).read_bytes()
    assert gen_bytes == ver_bytes
    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert set(manifest) == MANIFEST_KEYS
    assert "verification_report" in manifest
    assert manifest["verification_report"] is None
    assert manifest["assets"] == []
    assert manifest["verification_run_id"] == "foo-attempt-3"


def test_candidate_with_null_report_raises_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance(
            "comp-foo", _inputs({"foo.py": "x = 1\n"}, None), repo_root
        )

    assert not _gen_path(repo_root).exists()
    assert not _ver_path(repo_root).exists()
    assert _all_files(repo_root) == set()


def test_candidate_with_null_report_leaves_existing_copies_untouched(tmp_path):
    repo_root = tmp_path / "repo"
    gen_file = _gen_path(repo_root)
    ver_file = _ver_path(repo_root)
    gen_file.parent.mkdir(parents=True)
    ver_file.parent.mkdir(parents=True)
    stale = json.dumps(_stale_manifest(), indent=4).encode("utf-8")
    gen_file.write_bytes(stale)
    ver_file.write_bytes(stale)
    files_before = _all_files(repo_root)

    with pytest.raises(provenance_writer.MissingInputError):
        provenance_writer.write_provenance(
            "comp-foo", _inputs({"foo.py": "x = 1\n"}, None), repo_root
        )

    assert gen_file.read_bytes() == stale
    assert ver_file.read_bytes() == stale
    assert _all_files(repo_root) == files_before