# hotdocs-criterion: sha256:13a7af310a9601b340edd018e8d8113f0f1ae76c1e71b98f80b49977d8e4146f
"""AC-PROV-015: main(argv) implements `hotdocs provenance write <component-id> [--repo-root=<dir>]`.

Covers R-PROV-015.
"""

import io
import json
import sys

import pytest

import provenance_writer


def _hash(ch):
    return "sha256:" + ch * 64


def _valid_document():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": _hash("a"),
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
        "verification_report": {
            "component_id": "comp-foo",
            "criteria": [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
            ],
            "requirement_results": {"R-FOO-001": "pass"},
            "interface_drift": False,
            "interface_drift_findings": [],
            "mutation_score": 0.92,
            "mutation_error": None,
            "mutation_threshold": 0.8,
            "mutation_mutants": 25,
            "mutation_killed": 23,
            "mutation_survivors": [],
            "assets": [
                {
                    "kind": "python",
                    "path": ".",
                    "definition_sha256": None,
                    "adapter_sha256": _hash("b"),
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None,
                }
            ],
            "drivers": [],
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
        "spec_bundle_parts": {"spec": _hash("c"), "dependency_code": _hash("d")},
    }


def _set_stdin(monkeypatch, text):
    stream = io.TextIOWrapper(io.BytesIO(text.encode("utf-8")), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", stream)


def _manifest_paths(root):
    return (
        root / "gen" / "foo" / ".provenance.json",
        root / "verification" / "foo" / ".provenance.json",
    )


def _files_under(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def test_equals_form_repo_root_valid_input_returns_0_and_writes_both(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))

    code = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])

    assert code == 0
    gen_path, ver_path = _manifest_paths(repo)
    assert gen_path.is_file()
    assert ver_path.is_file()
    json.loads(gen_path.read_text(encoding="utf-8"))
    json.loads(ver_path.read_text(encoding="utf-8"))


def test_space_form_repo_root_valid_input_returns_0_and_writes_both(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))

    code = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root", str(repo)])

    assert code == 0
    gen_path, ver_path = _manifest_paths(repo)
    assert gen_path.is_file()
    assert ver_path.is_file()


def test_missing_license_scan_result_returns_1_and_writes_nothing(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    doc = _valid_document()
    del doc["license_scan_result"]
    _set_stdin(monkeypatch, json.dumps(doc))

    code = provenance_writer.main(["provenance", "write", "comp-foo", "--repo-root=" + str(repo)])

    assert code == 1
    for p in _manifest_paths(repo):
        assert not p.exists()
    assert _files_under(repo) == []
    assert _files_under(cwd) == []


@pytest.mark.parametrize(
    "argv",
    [
        ["provenance", "write"],
        ["provenance", "write", "comp-foo", "--bogus-flag"],
        ["provenance", "write", "comp-foo", "--repo-root"],
        ["provenance", "write", "comp-foo", "comp-bar"],
    ],
)
def test_usage_errors_return_2(tmp_path, monkeypatch, argv):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, json.dumps(_valid_document()))

    code = provenance_writer.main(list(argv))

    assert code == 2
    for p in _manifest_paths(tmp_path):
        assert not p.exists()


def test_malformed_json_on_stdin_returns_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _set_stdin(monkeypatch, "{not valid json")

    code = provenance_writer.main(["provenance", "write", "comp-foo"])

    assert code == 2
    for p in _manifest_paths(tmp_path):
        assert not p.exists()