# hotdocs-criterion: sha256:d502b82e4ab640c5a5d0d1229079ceee277da264503e608571ba250590b462d6
import inspect
import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _make_check_readiness(calls, report):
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
        calls.append(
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
        return report

    return fake_check_readiness


def _make_last_requirement_failures(calls, results):
    remaining = list(results)

    def fake_last_requirement_failures(component_id, repo_root):
        calls.append({"component_id": component_id, "repo_root": repo_root})
        if remaining:
            return remaining.pop(0)
        return []

    return fake_last_requirement_failures


def _not_ready_report():
    return {
        "scope": "blast-radius",
        "ready": False,
        "components": {
            "comp-a": {
                "hit": False,
                "reason": "no manifest",
                "verification_report": None,
                "license_scan": None,
                "secret_scan": None,
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": {"flagged": False, "matches": []},
        "not_ready_reasons": ["comp-a: provenance miss"],
    }


def _ready_report():
    return {
        "scope": "whole-corpus",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
    }


def test_verify_text_not_ready_passes_changed_model_seed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cr_calls = []
    lrf_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(cr_calls, _not_ready_report()),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_requirement_failures(lrf_calls, []),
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
    assert len(cr_calls) == 1
    call = cr_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert not isinstance(call["seed"], bool)
    assert lrf_calls == []


def test_verify_json_ready_without_changed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cr_calls = []
    lrf_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(cr_calls, _ready_report()),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_requirement_failures(lrf_calls, []),
    )

    code = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out

    assert code == 0
    data = json.loads(out)
    assert field(data, "ready") is True
    assert len(cr_calls) == 1
    assert not cr_calls[0]["changed_ids"]
    assert lrf_calls == []


def test_track_feedback_prints_failures_then_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cr_calls = []
    lrf_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(cr_calls, _ready_report()),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_requirement_failures(lrf_calls, [["R-A-001", "R-A-002"], []]),
    )

    code1 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out1 = capsys.readouterr().out
    code2 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out2 = capsys.readouterr().out

    assert code1 == 0
    assert code2 == 0
    assert out1.strip() == "R-A-001,R-A-002"
    assert out2.strip() == ""
    assert len(lrf_calls) == 2
    assert all(c["component_id"] == "comp-a" for c in lrf_calls)
    assert cr_calls == []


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
def test_usage_errors_return_2_and_call_nothing(argv, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cr_calls = []
    lrf_calls = []
    monkeypatch.setattr(
        provenance_tracker,
        "check_readiness",
        _make_check_readiness(cr_calls, _ready_report()),
    )
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        _make_last_requirement_failures(lrf_calls, [["R-A-001"]]),
    )

    code = provenance_tracker.main(list(argv))
    captured = capsys.readouterr()

    assert code == 2
    assert cr_calls == []
    assert lrf_calls == []
    assert "Traceback" not in captured.err