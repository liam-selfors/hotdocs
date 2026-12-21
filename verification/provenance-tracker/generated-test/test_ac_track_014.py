# hotdocs-criterion: sha256:4f6cb2d6ba04eadc77b49a0fd81f6101333b487c1ef3a054a4494149b1ffc390
import json

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class Recorder:
    def __init__(self):
        self.readiness_calls = []
        self.feedback_calls = []
        self.readiness_result = None
        self.feedback_results = []

    def check_readiness(
        self,
        repo_root,
        changed_ids=None,
        model=None,
        seed=0,
        llm_backend=None,
        *,
        rerun_on_env_drift=False,
    ):
        self.readiness_calls.append(
            {
                "repo_root": repo_root,
                "changed_ids": changed_ids,
                "model": model,
                "seed": seed,
                "llm_backend": llm_backend,
                "rerun_on_env_drift": rerun_on_env_drift,
            }
        )
        return self.readiness_result

    def last_requirement_failures(self, component_id, repo_root):
        self.feedback_calls.append(
            {"component_id": component_id, "repo_root": repo_root}
        )
        if self.feedback_results:
            return self.feedback_results.pop(0)
        return []


def _report(ready, reasons, scope):
    return {
        "scope": scope,
        "ready": ready,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": list(reasons),
    }


@pytest.fixture
def rec(monkeypatch, tmp_path):
    r = Recorder()

    def fake_check_readiness(
        repo_root,
        changed_ids=None,
        model=None,
        seed=0,
        llm_backend=None,
        *,
        rerun_on_env_drift=False,
    ):
        return r.check_readiness(
            repo_root,
            changed_ids,
            model,
            seed,
            llm_backend,
            rerun_on_env_drift=rerun_on_env_drift,
        )

    def fake_last_requirement_failures(component_id, repo_root):
        return r.last_requirement_failures(component_id, repo_root)

    monkeypatch.setattr(provenance_tracker, "check_readiness", fake_check_readiness)
    monkeypatch.setattr(
        provenance_tracker,
        "last_requirement_failures",
        fake_last_requirement_failures,
    )
    monkeypatch.chdir(tmp_path)
    return r


def test_verify_not_ready_with_changed_model_seed(rec, tmp_path, capsys):
    rec.readiness_result = _report(
        False, ["comp-a: provenance miss"], "blast-radius"
    )
    argv = [
        "verify",
        "--changed",
        "comp-a",
        "--changed=comp-b",
        "--model=m",
        "--seed",
        "3",
        "--repo-root=" + str(tmp_path),
    ]
    rc = provenance_tracker.main(argv)
    out = capsys.readouterr().out
    assert rc == 1
    lines = [line.strip() for line in out.splitlines()]
    assert "not ready" in lines
    assert "comp-a: provenance miss" in lines
    assert len(rec.readiness_calls) == 1
    call = rec.readiness_calls[0]
    assert list(call["changed_ids"]) == ["comp-a", "comp-b"]
    assert call["model"] == "m"
    assert call["seed"] == 3
    assert isinstance(call["seed"], int) and not isinstance(call["seed"], bool)
    assert rec.feedback_calls == []


def test_verify_ready_json_without_changed(rec, tmp_path, capsys):
    rec.readiness_result = _report(True, [], "whole-corpus")
    argv = ["verify", "--format=json", "--repo-root", str(tmp_path)]
    rc = provenance_tracker.main(argv)
    out = capsys.readouterr().out
    assert rc == 0
    doc = json.loads(out)
    assert field(doc, "ready") is True
    assert len(rec.readiness_calls) == 1
    changed = rec.readiness_calls[0]["changed_ids"]
    assert not changed
    assert rec.feedback_calls == []


def test_track_feedback_prints_failures_then_nothing(rec, capsys):
    rec.feedback_results = [["R-A-001", "R-A-002"], []]

    rc1 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out1 = capsys.readouterr().out
    assert rc1 == 0
    assert out1.strip() == "R-A-001,R-A-002"

    rc2 = provenance_tracker.main(["track", "feedback", "comp-a"])
    out2 = capsys.readouterr().out
    assert rc2 == 0
    assert out2.strip() == ""

    assert len(rec.feedback_calls) == 2
    assert all(c["component_id"] == "comp-a" for c in rec.feedback_calls)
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
def test_usage_errors_return_2_and_call_nothing(rec, argv, capsys):
    rec.readiness_result = _report(True, [], "whole-corpus")
    rec.feedback_results = [["R-X-001"]]
    rc = provenance_tracker.main(list(argv))
    capsys.readouterr()
    assert rc == 2
    assert rec.readiness_calls == []
    assert rec.feedback_calls == []