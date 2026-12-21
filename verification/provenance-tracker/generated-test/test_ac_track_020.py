# hotdocs-criterion: sha256:cad983dfd03c5dae72381c5b76aa9b1b9859cf474cdc35e2b20aa158829da4bf
import provenance_tracker


class _Report(dict):
    """A VerifyReport readable both as a dict and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def _ready_report():
    return _Report(
        {
            "scope": "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
        }
    )


def _install_fake(monkeypatch):
    calls = []

    def fake_check_readiness(*args, **kwargs):
        calls.append({"args": args, "kwargs": dict(kwargs)})
        return _ready_report()

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    return calls


def test_rerun_on_env_drift_flag_passed_true(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    rc = provenance_tracker.main(
        ["verify", "--rerun-on-env-drift", "--repo-root=" + str(tmp_path)]
    )
    assert rc == 0
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert "rerun_on_env_drift" in kwargs
    assert kwargs["rerun_on_env_drift"] is True


def test_without_flag_rerun_on_env_drift_absent_or_false(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    provenance_tracker.main(["verify", "--repo-root=" + str(tmp_path)])
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    if "rerun_on_env_drift" in kwargs:
        assert kwargs["rerun_on_env_drift"] is False


def test_flag_with_value_is_usage_error(tmp_path, monkeypatch, capsys):
    calls = _install_fake(monkeypatch)
    monkeypatch.chdir(tmp_path)
    rc = provenance_tracker.main(["verify", "--rerun-on-env-drift=yes"])
    captured = capsys.readouterr()
    assert rc == 2
    assert calls == []
    assert "Traceback" not in captured.err
    lines = [line for line in captured.err.splitlines() if line.strip()]
    assert len(lines) >= 1
    usage_error_lines = [
        line for line in lines if line.strip().lower().startswith("usage error")
    ]
    assert len(lines) == 1 or len(usage_error_lines) == 1