# hotdocs-criterion: sha256:19fe16b7cc9d71157e981930b184e5cc41a5a280a0322bf3e81b68be0bbb7eaf
import provenance_tracker


def _report():
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
        "notes": [],
    }


def _install_fake(monkeypatch):
    calls = []

    def fake_check_readiness(*args, **kwargs):
        calls.append({"args": args, "kwargs": dict(kwargs)})
        return _report()

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    return calls


def test_ac_track_020_flag_passed_true(monkeypatch, tmp_path, capsys):
    calls = _install_fake(monkeypatch)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    code = provenance_tracker.main(
        ["verify", "--rerun-on-env-drift", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()

    assert code == 0
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert "rerun_on_env_drift" in kwargs
    assert kwargs["rerun_on_env_drift"] is True


def test_ac_track_020_flag_absent_not_true(monkeypatch, tmp_path, capsys):
    calls = _install_fake(monkeypatch)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    code = provenance_tracker.main(["verify", "--repo-root=" + str(repo_root)])
    capsys.readouterr()

    assert code == 0
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert ("rerun_on_env_drift" not in kwargs) or (kwargs["rerun_on_env_drift"] is False)


def test_ac_track_020_flag_with_value_is_usage_error(monkeypatch, tmp_path, capsys):
    calls = _install_fake(monkeypatch)

    code = provenance_tracker.main(["verify", "--rerun-on-env-drift=yes"])
    captured = capsys.readouterr()

    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    assert lines[0].startswith("usage error: ")
    assert "Traceback" not in captured.err
    assert calls == []