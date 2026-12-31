# hotdocs-criterion: sha256:324caeb0d12e570d2542a84d37869752a3b0f5ce26fbe699a3f3a2098f3644a9
import io
import json
import sys

import pytest

import provenance_writer


def _hash(ch):
    return "sha256:" + ch * 64


def _valid_doc():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": _hash("a"),
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"foo.py": "def f():\n    return 1\n"},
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
            "containment": None,
            "overall": "pass",
        },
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


def _manifests(root):
    return (
        root / "gen" / "foo" / ".provenance.json",
        root / "verification" / "foo" / ".provenance.json",
    )


def _files_under(root):
    return [p for p in root.rglob("*") if p.is_file()]


@pytest.fixture
def workdirs(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    return repo, cwd


def test_valid_document_equals_form_returns_0_and_writes_both(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root=" + str(repo)]
    )
    assert rc == 0
    for path in _manifests(repo):
        assert path.is_file()
    assert _files_under(cwd) == []


def test_valid_document_space_form_returns_0_and_writes_both(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root", str(repo)]
    )
    assert rc == 0
    for path in _manifests(repo):
        assert path.is_file()
    assert _files_under(cwd) == []


def test_missing_license_scan_result_returns_1_and_writes_nothing(workdirs, monkeypatch):
    repo, cwd = workdirs
    doc = _valid_doc()
    del doc["license_scan_result"]
    _set_stdin(monkeypatch, json.dumps(doc))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root=" + str(repo)]
    )
    assert rc == 1
    for path in _manifests(repo):
        assert not path.exists()
    assert _files_under(repo) == []
    assert _files_under(cwd) == []


def test_missing_component_id_returns_2(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write"])
    assert rc == 2
    assert _files_under(cwd) == []


def test_unknown_flag_returns_2(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--bogus-flag"])
    assert rc == 2
    assert _files_under(cwd) == []


def test_malformed_json_returns_2(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, "{not valid json")
    rc = provenance_writer.main(["provenance", "write", "comp-foo"])
    assert rc == 2
    assert _files_under(cwd) == []


def test_repo_root_without_value_returns_2(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root"])
    assert rc == 2
    assert _files_under(cwd) == []


def test_second_positional_returns_2(workdirs, monkeypatch):
    repo, cwd = workdirs
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "comp-bar"])
    assert rc == 2
    assert _files_under(cwd) == []