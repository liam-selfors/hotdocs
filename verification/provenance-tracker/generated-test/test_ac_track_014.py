# hotdocs-criterion: sha256:79451cf7dc162b412582a7327966b99faa4b238cab92f53c979e81aa0cc78fb4
import inspect
import json
from pathlib import Path

import pytest

import provenance_tracker


def _check_readiness_signature(
    repo_root,
    changed_ids=None,
    model=None,
    seed=0,
    llm_backend=None,
    *,
    rerun_on_env_drift=False,
    rerun=None,
):
    return None


_SIG = inspect.signature(_check_readiness_signature)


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


class _Fakes:
    def __init__(self, monkeypatch, report=None, failures_sequence=None):
        self.readiness_calls = []
        self.failures_calls = []
        self._report = report if report is not None else _report(True, [])
        self._failures = list(failures_sequence or [])

        def fake_check_readiness(*args, **kwargs):
            bound = _SIG.bind(*args, **kwargs)
            bound.apply_defaults()
            self.readiness_calls.append(dict(bound.arguments))
            if self._report.get("scope") == "whole-corpus" and bound.arguments.get("changed_ids"):
                rep = dict(self._report)
                rep["scope"] = "blast-radius"
                return rep
            return self._report

        def fake_last_requirement_failures(component_id, repo_root):
            self.failures_calls.append((component_id, repo_root))
            if self._failures:
                return list(self._failures.pop(0))
            return []

        monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
        monkeypatch.setattr(
            provenance_tracker, "last_requirement_failures", fake_last_requirement_failures
        )


def test_verify_not_ready_with_changed_model_and_seed(monkeypatch, tmp_path, capsys):
    fakes = _Fakes(
        monkeypatch, report=_report(False, ["comp-a: provenance miss"])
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
    lines = [line.strip() for line in out.splitlines()]
    assert "not ready" in lines
    assert "comp-a: provenance miss" in lines
    assert len(fakes.readiness_calls) == 1
    call = fakes.readiness_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert isinstance(call["seed"], int)
    assert fakes.failures_calls == []


def test_verify_ready_json_without_changed(monkeypatch, tmp_path, capsys):
    fakes = _Fakes(monkeypatch, report=_report(True, []))
    code = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert doc["ready"] is True
    assert len(fakes.readiness_calls) == 1
    assert fakes.readiness_calls[0]["changed_ids"] in (None, [])
    assert fakes.failures_calls == []


def test_track_feedback_prints_failures_then_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    fakes = _Fakes(monkeypatch, failures_sequence=[["R-A-001", "R-A-002"], []])

    code1 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out1 = capsys.readouterr().out
    code2 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out2 = capsys.readouterr().out

    assert code1 == 0
    assert code2 == 0
    assert out1.strip() == "R-A-001,R-A-002"
    assert out2.strip() == ""
    assert len(fakes.failures_calls) == 2
    assert all(call[0] == "comp-a" for call in fakes.failures_calls)
    assert fakes.readiness_calls == []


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
def test_usage_errors_return_2_and_call_no_fake(monkeypatch, tmp_path, capsys, argv):
    monkeypatch.chdir(tmp_path)
    fakes = _Fakes(monkeypatch, failures_sequence=[["R-A-001"]])
    code = provenance_tracker.main(list(argv))
    capsys.readouterr()
    assert code == 2
    assert fakes.readiness_calls == []
    assert fakes.failures_calls == []