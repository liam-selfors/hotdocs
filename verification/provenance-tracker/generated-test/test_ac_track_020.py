# hotdocs-criterion: sha256:73100b121dada7e92e09cf5bed27eb55924c87c51b9e0221a0b58fc2ec68b541
import provenance_tracker


def _ready_report():
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
    }


def _install_fake(monkeypatch):
    calls = []

    def fake_check_readiness(*args, **kwargs):
        calls.append((args, dict(kwargs)))
        return _ready_report()

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    return calls


def test_rerun_on_env_drift_flag_passed_true(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    rc = provenance_tracker.main(
        ["verify", "--rerun-on-env-drift", "--repo-root=" + str(tmp_path)]
    )
    capsys.readouterr()
    assert rc == 0
    assert len(calls) == 1
    _args, kwargs = calls[0]
    assert "rerun_on_env_drift" in kwargs
    assert kwargs["rerun_on_env_drift"] is True


def test_without_flag_rerun_on_env_drift_absent_or_false(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    rc = provenance_tracker.main(["verify", "--repo-root=" + str(tmp_path)])
    capsys.readouterr()
    assert rc == 0
    assert len(calls) == 1
    _args, kwargs = calls[0]
    if "rerun_on_env_drift" in kwargs:
        assert kwargs["rerun_on_env_drift"] is False


def test_rerun_on_env_drift_with_value_is_usage_error(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    monkeypatch.chdir(tmp_path)
    rc = provenance_tracker.main(["verify", "--rerun-on-env-drift=yes"])
    captured = capsys.readouterr()
    assert rc == 2
    assert calls == []
    err = captured.err
    assert "Traceback" not in err
    lines = [line for line in err.splitlines() if line.strip()]
    assert len(lines) >= 1
    cause_lines = [line for line in lines if "usage error" in line.lower()]
    if cause_lines:
        assert len(cause_lines) == 1
    else:
        assert len(lines) == 1