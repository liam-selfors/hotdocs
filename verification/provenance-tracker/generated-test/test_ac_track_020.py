# hotdocs-criterion: sha256:abe71b236fc3d99b6b14e90b0933f399b40e3490d2db1f23075563ff967ed915
"""AC-TRACK-020: main accepts --rerun-on-env-drift (no value) and passes
rerun_on_env_drift to check_readiness by keyword (R-TRACK-018)."""

import provenance_tracker


def _make_fake(calls):
    def fake_check_readiness(*args, **kwargs):
        calls.append({"args": args, "kwargs": dict(kwargs)})
        return {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
            "notes": [],
        }

    return fake_check_readiness


def test_rerun_on_env_drift_flag_passed_by_keyword(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _make_fake(calls))
    repo_root = str(tmp_path)

    # With the flag: returns 0 and rerun_on_env_drift True was passed.
    code = provenance_tracker.main(
        ["verify", "--rerun-on-env-drift", "--repo-root=" + repo_root]
    )
    capsys.readouterr()
    assert code == 0
    assert len(calls) == 1
    assert "rerun_on_env_drift" in calls[0]["kwargs"]
    assert calls[0]["kwargs"]["rerun_on_env_drift"] is True


def test_no_flag_passes_no_or_false_rerun_on_env_drift(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _make_fake(calls))
    repo_root = str(tmp_path)

    provenance_tracker.main(["verify", "--repo-root=" + repo_root])
    capsys.readouterr()
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    if "rerun_on_env_drift" in kwargs:
        assert kwargs["rerun_on_env_drift"] is False


def test_value_given_to_rerun_on_env_drift_is_usage_error(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(provenance_tracker, "check_readiness", _make_fake(calls))
    monkeypatch.chdir(tmp_path)

    code = provenance_tracker.main(["verify", "--rerun-on-env-drift=yes"])
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected output on stderr"
    assert lines[0].startswith("usage error: ")
    assert calls == []