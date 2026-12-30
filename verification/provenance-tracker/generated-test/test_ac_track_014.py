# hotdocs-criterion: sha256:319ef6f4c779342366c2c13a00af3d3034772d8b2784636227b1bd2b0b25cf3b
import json

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _report(ready, reasons):
    return {
        "scope": "whole-corpus",
        "ready": ready,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": list(reasons),
        "notes": [],
    }


class _Recorder:
    def __init__(self):
        self.readiness_calls = []
        self.feedback_calls = []


def _install_fakes(monkeypatch, readiness_result=None, feedback_results=None):
    rec = _Recorder()
    feedback_queue = list(feedback_results or [])

    def fake_check_readiness(
        repo_root,
        changed_ids=None,
        model=None,
        seed=0,
        llm_backend=None,
        *,
        rerun_on_env_drift=False,
        rerun=None,
    ):
        rec.readiness_calls.append(
            {
                "repo_root": repo_root,
                "changed_ids": changed_ids,
                "model": model,
                "seed": seed,
                "llm_backend": llm_backend,
                "rerun_on_env_drift": rerun_on_env_drift,
                "rerun": rerun,
            }
        )
        return readiness_result

    def fake_last_requirement_failures(component_id, repo_root):
        rec.feedback_calls.append(
            {"component_id": component_id, "repo_root": repo_root}
        )
        if feedback_queue:
            return feedback_queue.pop(0)
        return []

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
    )
    return rec


def test_verify_not_ready_with_changed_model_and_seed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rec = _install_fakes(
        monkeypatch,
        readiness_result=_report(False, ["comp-a: provenance miss"]),
    )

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

    assert len(rec.readiness_calls) == 1
    call = rec.readiness_calls[0]
    assert call["changed_ids"] is not None
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert isinstance(call["seed"], int) and not isinstance(call["seed"], bool)
    assert call["seed"] == 3


def test_verify_ready_json_without_changed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rec = _install_fakes(monkeypatch, readiness_result=_report(True, []))

    code = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out

    assert code == 0
    doc = json.loads(out)
    assert field(doc, "ready") is True

    assert len(rec.readiness_calls) == 1
    assert rec.readiness_calls[0]["changed_ids"] is None


def test_track_feedback_prints_failures_then_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rec = _install_fakes(
        monkeypatch,
        readiness_result=_report(True, []),
        feedback_results=[["R-A-001", "R-A-002"], []],
    )

    first = provenance_tracker.main(["track", "feedback", "comp-a"])
    first_out = capsys.readouterr().out
    second = provenance_tracker.main(["track", "feedback", "comp-a"])
    second_out = capsys.readouterr().out

    assert first == 0
    assert second == 0
    assert first_out.strip() == "R-A-001,R-A-002"
    assert second_out.strip() == ""

    assert len(rec.feedback_calls) == 2
    assert all(c["component_id"] == "comp-a" for c in rec.feedback_calls)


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
def test_usage_errors_return_2_and_call_no_fake(argv, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rec = _install_fakes(
        monkeypatch,
        readiness_result=_report(True, []),
        feedback_results=[["R-A-001"]],
    )

    code = provenance_tracker.main(list(argv))
    capsys.readouterr()

    assert code == 2
    assert rec.readiness_calls == []
    assert rec.feedback_calls == []