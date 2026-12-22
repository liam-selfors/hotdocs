# hotdocs-criterion: sha256:b99acea88edb6dd93778d2908c186f4c2f2455f987d66089833341838dd5c3a3
import pytest

import provenance_tracker


def _install_fakes(monkeypatch, log_path):
    def fake_check_readiness(repo_root, changed_ids=None, model=None, seed=0,
                             llm_backend=None, *, rerun_on_env_drift=False,
                             rerun=None):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("check_readiness\n")
        return {
            "scope": "blast-radius" if changed_ids else "whole-corpus",
            "ready": True,
            "components": {},
            "capabilities": {},
            "secret_scan": None,
            "not_ready_reasons": [],
        }

    def fake_last_requirement_failures(component_id, repo_root):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("last_requirement_failures\n")
        return []

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def _run(argv, capsys):
    capsys.readouterr()
    code = provenance_tracker.main(argv)
    captured = capsys.readouterr()
    lines = captured.err.splitlines()
    first = lines[0] if lines else ""
    return code, first


def test_ac_track_023_flag_followed_by_option_has_no_value(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _install_fakes(monkeypatch, log_path)
    monkeypatch.chdir(repo_root)

    cases = [
        (["verify", "--model", "--repo-root=" + str(repo_root)], "--model"),
        (["verify", "--changed", "--model=m"], "--changed"),
        (["verify", "--seed", "--format=json"], "--seed"),
        (["verify", "--repo-root", "--rerun-on-env-drift"], "--repo-root"),
    ]
    for argv, flag in cases:
        code, first = _run(argv, capsys)
        assert code == 2, (argv, code, first)
        assert first.startswith("usage error: "), (argv, first)
        assert flag in first, (argv, flag, first)
        assert _calls(log_path) == [], (argv, _calls(log_path))

    assert _calls(log_path) == []


def test_ac_track_023_model_value_blank_or_dash_is_usage_error(tmp_path, monkeypatch, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _install_fakes(monkeypatch, log_path)
    monkeypatch.chdir(repo_root)

    cases = [
        (["verify", "--model=--repo-root=x"],
         "usage error: --model needs a model id, not '--repo-root=x'"),
        (["verify", "--model="],
         "usage error: --model needs a model id, not ''"),
        (["verify", "--model", "-x"],
         "usage error: --model needs a model id, not '-x'"),
    ]
    for argv, expected in cases:
        code, first = _run(argv, capsys)
        assert code == 2, (argv, code, first)
        assert first == expected, (argv, first)
        assert _calls(log_path) == [], (argv, _calls(log_path))

    assert _calls(log_path) == []