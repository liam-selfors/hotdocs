# hotdocs-criterion: sha256:3d002e7364b1864c16deb39e3d0ae1fb1859c5e1131f7a307ee9cdb97ad72e1f
"""AC-PROV-015: main(argv) implements the provenance-writer CLI contract (R-PROV-015)."""

import io
import json
import sys

import pytest

import provenance_writer


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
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


def _valid_document():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "a" * 64,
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
        },
        "verification_report": _verification_report(),
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _set_stdin(monkeypatch, text):
    stream = io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", stream)


def _manifest_paths(root):
    return [
        root / "gen" / "foo" / ".provenance.json",
        root / "verification" / "foo" / ".provenance.json",
    ]


def test_valid_document_with_repo_root_equals_form(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])
    assert rc == 0
    for path in _manifest_paths(repo):
        assert path.is_file(), path


def test_missing_license_scan_result_returns_1_and_writes_nothing(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(tmp_path)
    doc = _valid_document()
    del doc["license_scan_result"]
    _set_stdin(monkeypatch, json.dumps(doc))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])
    assert rc == 1
    for path in _manifest_paths(repo):
        assert not path.exists(), path
    for path in _manifest_paths(tmp_path):
        assert not path.exists(), path


def test_missing_component_id_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write"])
    assert rc == 2


def test_unknown_flag_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--bogus-flag"])
    assert rc == 2


def test_malformed_json_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, "{ this is not json")
    rc = provenance_writer.main(["provenance", "write", "comp-foo"])
    assert rc == 2


def test_valid_document_with_repo_root_space_form(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root", str(repo)])
    assert rc == 0
    for path in _manifest_paths(repo):
        assert path.is_file(), path


def test_repo_root_without_value_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root"])
    assert rc == 2


def test_second_positional_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "comp-bar"])
    assert rc == 2