# hotdocs-criterion: sha256:32434daa3a6d642a45a21592256e04833b1c0df3fbe680876a9f0633581e7f4f
"""AC-TRACK-014: the CLI's `verify` and `track feedback` commands, driven
through `main(argv)` with `check_readiness` and `last_requirement_failures`
replaced by recording fakes on the module's own global names.
"""

import inspect
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _reference_check_readiness(
    repo_root, changed_ids=None, model=None, seed=0, llm_backend=None
):
    """Documented signature of check_readiness, used only to normalize how
    the fake was called (positionally or by keyword)."""
    return None


_REF_SIG = inspect.signature(_reference_check_readiness)


def _verify_report(ready, not_ready_reasons, scope):
    return {
        "scope": scope,
        "ready": ready,
        "components": {},
        "capabilities": {},
        "secret_scan": None if ready is False else {
            "scope": "full",
            "gate_version": "secret_scanner@0.0.0",
            "flagged": False,
            "matches": [],
            "allowed": [],
            "unused_allowlist_entries": [],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        },
        "not_ready_reasons": list(not_ready_reasons),
    }


class _Recorder:
    def __init__(self):
        self.readiness_calls = []
        self.feedback_calls = []


def _install_fakes(monkeypatch, readiness_report=None, feedback_returns=None):
    rec = _Recorder()
    feedback_queue = list(feedback_returns or [])

    def fake_check_readiness(*args, **kwargs):
        bound = _REF_SIG.bind(*args, **kwargs)
        bound.apply_defaults()
        rec.readiness_calls.append(dict(bound.arguments))
        if readiness_report is None:
            return _verify_report(True, [], "whole-corpus")
        return readiness_report

    def fake_last_requirement_failures(*args, **kwargs):
        rec.feedback_calls.append((args, kwargs))
        if feedback_queue:
            return feedback_queue.pop(0)
        return []

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
    )
    return rec


def test_verify_not_ready_text_passes_changed_model_seed(monkeypatch, capsys, tmp_path):
    report = _verify_report(False, ["comp-a: provenance miss"], "blast-radius")
    rec = _install_fakes(monkeypatch, readiness_report=report)

    code = provenance_tracker.main(
        [
            "verify",
            "--changed",
            "comp-a",
            "--changed=comp-b",
            "--model=m",
            "--seed",
            "3",
            "--repo-root=" + str(tmp_path),
        ]
    )
    out = capsys.readouterr().out

    assert code == 1
    assert "not ready" in out
    assert "comp-a: provenance miss" in out
    assert rec.feedback_calls == []
    assert len(rec.readiness_calls) == 1
    call = rec.readiness_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert isinstance(call["seed"], int) and not isinstance(call["seed"], bool)
    assert Path(call["repo_root"]).resolve() == tmp_path.resolve()


def test_verify_ready_json_has_no_changed_ids(monkeypatch, capsys, tmp_path):
    report = _verify_report(True, [], "whole-corpus")
    rec = _install_fakes(monkeypatch, readiness_report=report)

    code = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out

    assert code == 0
    parsed = json.loads(out)
    assert field(parsed, "ready") is True
    assert rec.feedback_calls == []
    assert len(rec.readiness_calls) == 1
    call = rec.readiness_calls[0]
    assert not call["changed_ids"]
    assert Path(call["repo_root"]).resolve() == tmp_path.resolve()


def test_track_feedback_prints_failures_then_nothing(monkeypatch, capsys):
    rec = _install_fakes(
        monkeypatch, feedback_returns=[["R-A-001", "R-A-002"], []]
    )

    first = provenance_tracker.main(["track", "feedback", "comp-a"])
    first_out = capsys.readouterr().out
    second = provenance_tracker.main(["track", "feedback", "comp-a"])
    second_out = capsys.readouterr().out

    assert first == 0
    assert first_out.strip() == "R-A-001,R-A-002"
    assert second == 0
    assert second_out.strip() == ""
    assert len(rec.feedback_calls) == 2
    for args, kwargs in rec.feedback_calls:
        component = args[0] if args else kwargs.get("component_id")
        assert component == "comp-a"
    assert rec.readiness_calls == []


@pytest.mark.parametrize(
    "argv",
    [
        ["verify", "--seed=x"],
        ["verify", "--format=bogus"],
        ["verify", "--bogus"],
        ["verify", "--model"],
        ["track", "feedback"],
        ["build"],
    ],
)
def test_usage_errors_return_2_and_call_no_fake(monkeypatch, capsys, argv):
    rec = _install_fakes(monkeypatch)

    code = provenance_tracker.main(list(argv))
    captured = capsys.readouterr()

    assert code == 2
    assert rec.readiness_calls == []
    assert rec.feedback_calls == []
    assert "Traceback" not in captured.err