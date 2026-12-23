# hotdocs-criterion: sha256:cb9b061c448fcd994747af934893bcad7b81138c4b27d215d292a80b54b4a357
import inspect
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _reference_check_readiness(
    repo_root,
    changed_ids=None,
    model=None,
    seed=0,
    llm_backend=None,
    *,
    rerun_on_env_drift=False,
    rerun=None,
):
    pass


_CHECK_SIG = inspect.signature(_reference_check_readiness)


def _make_check_readiness(calls, report):
    def fake_check_readiness(*args, **kwargs):
        bound = _CHECK_SIG.bind(*args, **kwargs)
        bound.apply_defaults()
        calls.append(dict(bound.arguments))
        return report

    return fake_check_readiness


def _make_last_failures(calls, results):
    results = list(results)

    def fake_last_requirement_failures(component_id, repo_root):
        calls.append({"component_id": component_id, "repo_root": repo_root})
        return results.pop(0) if results else []

    return fake_last_requirement_failures


def _report(ready, scope, reasons):
    return {
        "scope": scope,
        "ready": ready,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": list(reasons),
    }


def test_verify_not_ready_with_changed_model_seed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    check_calls = []
    feedback_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(
            check_calls,
            _report(False, "blast-radius", ["comp-a: provenance miss"]),
        ),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_failures(feedback_calls, []),
    )

    rc = provenance_tracker.main(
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

    assert rc == 1
    assert "not ready" in out
    assert "comp-a: provenance miss" in out
    assert len(check_calls) == 1
    call = check_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert not isinstance(call["seed"], bool)
    assert feedback_calls == []


def test_verify_ready_json_without_changed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    check_calls = []
    feedback_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(check_calls, _report(True, "whole-corpus", [])),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_failures(feedback_calls, []),
    )

    rc = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out

    assert rc == 0
    doc = json.loads(out)
    assert field(doc, "ready") is True
    assert len(check_calls) == 1
    assert not check_calls[0]["changed_ids"]
    assert feedback_calls == []


def test_track_feedback_prints_failures_then_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    check_calls = []
    feedback_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(check_calls, _report(True, "whole-corpus", [])),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_failures(feedback_calls, [["R-A-001", "R-A-002"], []]),
    )

    rc1 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out1 = capsys.readouterr().out
    rc2 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out2 = capsys.readouterr().out

    assert rc1 == 0
    assert rc2 == 0
    assert out1.strip() == "R-A-001,R-A-002"
    assert out2.strip() == ""
    assert len(feedback_calls) == 2
    assert all(c["component_id"] == "comp-a" for c in feedback_calls)
    assert check_calls == []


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
def test_usage_errors_return_2_and_call_nothing(tmp_path, monkeypatch, capsys, argv):
    monkeypatch.chdir(tmp_path)
    check_calls = []
    feedback_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(check_calls, _report(True, "whole-corpus", [])),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_failures(feedback_calls, [["R-X-001"]]),
    )

    rc = provenance_tracker.main(list(argv))
    captured = capsys.readouterr()

    assert rc == 2
    assert check_calls == []
    assert feedback_calls == []
    assert "Traceback" not in captured.err