# hotdocs-criterion: sha256:02cf4b4fc2458d7ef6815a9c0081588d524ca561e2d0c87dcf3bab7e9b312180
import provenance_tracker


def _install_fakes(monkeypatch, tmp_path):
    log = tmp_path / "fake_calls.log"
    log.write_text("", encoding="utf-8")

    def fake_check_readiness(*args, **kwargs):
        with open(str(log), "a", encoding="utf-8") as fh:
            fh.write("check_readiness\n")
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
        with open(str(log), "a", encoding="utf-8") as fh:
            fh.write("last_requirement_failures\n")
        return []

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
    )
    return log


def _first_stderr_line(err):
    lines = err.splitlines()
    assert lines, "expected something on stderr"
    return lines[0]


def test_flag_followed_by_option_has_no_value(monkeypatch, tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = _install_fakes(monkeypatch, tmp_path)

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
        assert flag in first, (argv, flag, first)
        assert "Traceback" not in captured.err

    assert log.read_text(encoding="utf-8") == ""


def test_blank_or_dash_model_value_is_usage_error(monkeypatch, tmp_path, capsys):
    log = _install_fakes(monkeypatch, tmp_path)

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
        first = _first_stderr_line(captured.err)
        assert first == expected, (argv, first)
        assert "Traceback" not in captured.err

    assert log.read_text(encoding="utf-8") == ""