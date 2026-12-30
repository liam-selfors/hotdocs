# hotdocs-criterion: sha256:c66f20286000f93e141bb13ac1babb12b17cc26526b1c5dabe1611dbf4a9385a
import json
from pathlib import Path

import pytest

import provenance_tracker


def _install_fakes(monkeypatch, log_path):
    def fake_check_readiness(*args, **kwargs):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("check_readiness " + repr((args, sorted(kwargs))) + "\n")
        return {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
            "notes": [],
        }

    def fake_last_requirement_failures(*args, **kwargs):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("last_requirement_failures " + repr((args, sorted(kwargs))) + "\n")
        return []

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
    )


def _first_stderr_line(err):
    lines = err.splitlines()
    assert lines, "expected something on stderr"
    return lines[0]


def _calls(log_path):
    if not log_path.exists():
        return []
    return [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture
def setup(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _install_fakes(monkeypatch, log_path)
    return repo_root, log_path


def test_flag_followed_by_option_has_no_value(setup, capsys):
    repo_root, log_path = setup
    cases = [
        (["verify", "--model", "--repo-root=" + str(repo_root)], "--model"),
        (["verify", "--changed", "--model=m"], "--changed"),
        (["verify", "--seed", "--format=json"], "--seed"),
        (["verify", "--repo-root", "--rerun-on-env-drift"], "--repo-root"),
    ]
    for argv, flag in cases:
        capsys.readouterr()
        code = provenance_tracker.main(list(argv))
        captured = capsys.readouterr()
        assert code == 2, (argv, code, captured.err)
        first = _first_stderr_line(captured.err)
        assert first.startswith("usage error: "), (argv, first)
        assert flag in first, (argv, first)
        assert "Traceback" not in captured.err
        assert _calls(log_path) == [], (argv, _calls(log_path))


def test_model_value_blank_or_starting_with_dash(setup, capsys):
    repo_root, log_path = setup
    cases = [
        (
            ["verify", "--model=--repo-root=x"],
            "usage error: --model needs a model id, not '--repo-root=x'",
        ),
        (
            ["verify", "--model="],
            "usage error: --model needs a model id, not ''",
        ),
        (
            ["verify", "--model", "-x"],
            "usage error: --model needs a model id, not '-x'",
        ),
    ]
    for argv, expected in cases:
        capsys.readouterr()
        code = provenance_tracker.main(list(argv))
        captured = capsys.readouterr()
        assert code == 2, (argv, code, captured.err)
        assert _first_stderr_line(captured.err) == expected, (argv, captured.err)
        assert "Traceback" not in captured.err
        assert _calls(log_path) == [], (argv, _calls(log_path))