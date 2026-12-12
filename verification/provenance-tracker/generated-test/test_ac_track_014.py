# hotdocs-criterion: sha256:053467dfbad03772fcde53c0a790fe145430bb2e2d6df235f234c65ea7ddd9fc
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
    }


class Recorder:
    def __init__(self):
        self.readiness_calls = []
        self.feedback_calls = []
        self.readiness_result = _report(True, [])
        self.feedback_results = []

    def check_readiness(self, repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):
        self.readiness_calls.append(
            {
                "repo_root": repo_root,
                "changed_ids": changed_ids,
                "model": model,
                "seed": seed,
                "llm_backend": llm_backend,
            }
        )
        return self.readiness_result

    def last_requirement_failures(self, component_id, repo_root):
        self.feedback_calls.append({"component_id": component_id, "repo_root": repo_root})
        if self.feedback_results:
            return self.feedback_results.pop(0)
        return []


@pytest.fixture
def rec(monkeypatch):
    r = Recorder()
    monkeypatch.setattr(provenance_tracker, "check_readiness", r.check_readiness)
    monkeypatch.setattr(
        provenance_tracker, "last_requirement_failures", r.last_requirement_failures
    )
    return r


def test_verify_not_ready_with_changed_model_seed(rec, tmp_path, capsys):
    rec.readiness_result = _report(False, ["comp-a: provenance miss"])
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
    assert len(rec.readiness_calls) == 1
    call = rec.readiness_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert not isinstance(call["seed"], str)


def test_verify_ready_json_no_changed(rec, tmp_path, capsys):
    rec.readiness_result = _report(True, [])
    rc = provenance_tracker.main(
        ["verify", "--format=json", "--repo-root", str(tmp_path)]
    )
    out = capsys.readouterr().out
    assert rc == 0
    data = json.loads(out)
    assert data["ready"] is True
    assert len(rec.readiness_calls) == 1
    assert not rec.readiness_calls[0]["changed_ids"]


def test_track_feedback_prints_failures_then_nothing(rec, capsys):
    rec.feedback_results = [["R-A-001", "R-A-002"], []]
    rc1 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out1 = capsys.readouterr().out
    rc2 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out2 = capsys.readouterr().out
    assert rc1 == 0
    assert rc2 == 0
    assert out1.strip() == "R-A-001,R-A-002"
    assert out2.strip() == ""
    assert len(rec.feedback_calls) == 2
    assert rec.feedback_calls[0]["component_id"] == "comp-a"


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
def test_usage_errors_return_2_without_calls(rec, argv, capsys):
    rc = provenance_tracker.main(list(argv))
    captured = capsys.readouterr()
    assert rc == 2
    assert rec.readiness_calls == []
    assert rec.feedback_calls == []
    assert "Traceback" not in captured.err