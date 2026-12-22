# hotdocs-criterion: sha256:4cdae042caf81b952ef8b45495a4cb80f5874037ae330b0eb4a1cf68d6149a8c
"""AC-PROV-015: main(argv) implements `hotdocs provenance write <component-id> [--repo-root=<dir>]`."""

import io
import json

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
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _valid_doc():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:" + "0" * 64,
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
    }


def _set_stdin(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def _manifest_paths(root):
    return [
        root / "gen" / "foo" / ".provenance.json",
        root / "verification" / "foo" / ".provenance.json",
    ]


def _files_under(root):
    return [p for p in root.rglob("*") if p.is_file()]


def test_repo_root_equals_form_writes_both_files(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])
    assert rc == 0
    for p in _manifest_paths(repo):
        assert p.is_file(), p
        json.loads(p.read_text(encoding="utf-8"))


def test_missing_license_scan_result_returns_1_and_writes_nothing(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    doc = _valid_doc()
    del doc["license_scan_result"]
    _set_stdin(monkeypatch, json.dumps(doc))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])
    assert rc == 1
    for p in _manifest_paths(repo):
        assert not p.exists(), p
    assert _files_under(repo) == []
    assert _files_under(work) == []


def test_missing_component_id_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write"])
    assert rc == 2
    assert _files_under(tmp_path) == []


def test_bogus_flag_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--bogus-flag"])
    assert rc == 2
    assert _files_under(tmp_path) == []


def test_malformed_json_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, "{this is not json")
    rc = provenance_writer.main(["provenance", "write", "comp-foo"])
    assert rc == 2
    assert _files_under(tmp_path) == []


def test_repo_root_space_form_writes_both_files(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root", str(repo)])
    assert rc == 0
    for p in _manifest_paths(repo):
        assert p.is_file(), p
        json.loads(p.read_text(encoding="utf-8"))


def test_repo_root_with_no_value_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root"])
    assert rc == 2
    assert _files_under(tmp_path) == []


def test_second_positional_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_doc()))
    rc = provenance_writer.main(["provenance", "write", "comp-foo", "comp-bar"])
    assert rc == 2
    assert _files_under(tmp_path) == []