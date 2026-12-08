# hotdocs-criterion: sha256:af1df4dc7003934c5fbbf313bd6e7907af8dd65462a9f552cd10a657567240a5
import io
import json
import os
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
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "0" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }


def _generation_result():
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "1" * 64,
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


def _license_scan_result():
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


def _secret_scan_result():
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


def _valid_doc():
    return {
        "component_id": "comp-foo",
        "generation_result": _generation_result(),
        "verification_report": _verification_report(),
        "license_scan_result": _license_scan_result(),
        "secret_scan_result": _secret_scan_result(),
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
        "spec_bundle_parts": {"spec": "sha256:a", "dependency_code": "sha256:b"},
    }


def _set_stdin(monkeypatch, text):
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))


def _manifest_paths(root):
    return [
        root / "gen" / "foo" / ".provenance.json",
        root / "verification" / "foo" / ".provenance.json",
    ]


def _all_files(root):
    found = []
    for dirpath, _dirnames, filenames in os.walk(str(root)):
        for name in filenames:
            found.append(os.path.join(dirpath, name))
    return found


def test_valid_input_equals_form_writes_both_manifests(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root=" + str(repo)]
    )
    assert rc == 0
    for path in _manifest_paths(repo):
        assert path.is_file(), str(path)
        json.loads(path.read_text(encoding="utf-8"))


def test_missing_license_scan_result_returns_1_and_writes_nothing(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    doc = _valid_doc()
    del doc["license_scan_result"]
    _set_stdin(monkeypatch, json.dumps(doc))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root=" + str(repo)]
    )
    assert rc == 1
    for path in _manifest_paths(repo):
        assert not path.exists(), str(path)
    for path in _manifest_paths(cwd):
        assert not path.exists(), str(path)
    assert _all_files(repo) == []
    assert _all_files(cwd) == []


def test_missing_component_id_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write"])
    assert rc == 2


def test_bogus_flag_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--bogus-flag"])
    assert rc == 2


def test_malformed_json_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, "{not valid json")
    rc = provenance_writer.main(["provenance", "write", "comp-foo"])
    assert rc == 2


def test_valid_input_space_form_writes_both_manifests(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(
        ["provenance", "write", "comp-foo", "--repo-root", str(repo)]
    )
    assert rc == 0
    for path in _manifest_paths(repo):
        assert path.is_file(), str(path)


def test_repo_root_without_value_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root"])
    assert rc == 2


def test_second_positional_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "comp-bar"])
    assert rc == 2