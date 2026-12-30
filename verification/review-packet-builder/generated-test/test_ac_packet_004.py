# hotdocs-criterion: sha256:0c7ded5d71674d90859d9218c5994ed8fb7233c3fbcd8368ff4f0089f30742db
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _make_report():
    passing = {
        "id": "AC-FOO-001",
        "covers": "R-FOO-001",
        "kind": "compiled",
        "result": "pass",
    }
    failing = {
        "id": "AC-FOO-002",
        "covers": "R-FOO-002",
        "kind": "compiled",
        "result": "fail",
        "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
        "failure_origin": "implementation",
    }
    v = {
        "component_id": "comp-foo",
        "criteria": [passing, failing],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "fail",
    }
    l = {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    s = {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    hit = {
        "hit": True,
        "reason": None,
        "verification_report": v,
        "license_scan": l,
        "secret_scan": s,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": hit},
        "capabilities": {},
        "secret_scan": dict(s),
        "not_ready_reasons": [],
        "notes": [],
    }
    return report, v


def _write_stand_in(repo_root, report, log_path):
    target = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(report) + "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    target.write_text(source, encoding="utf-8")


def _setup_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root


def test_ac_packet_004_verification_results_shows_each_criterion(tmp_path):
    repo_root = _setup_repo(tmp_path)
    report, v = _make_report()
    log_path = tmp_path / "tracker.log"
    _write_stand_in(repo_root, report, log_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    results = field(packet, "verification_results")
    assert "comp-foo" in results
    comp_report = results["comp-foo"]
    assert comp_report is not None

    criteria = field(comp_report, "criteria")
    assert isinstance(criteria, list)
    assert len(criteria) == 2

    by_id = {field(c, "id"): c for c in criteria}
    assert set(by_id) == {"AC-FOO-001", "AC-FOO-002"}
    assert field(by_id["AC-FOO-001"], "result") == "pass"
    assert field(by_id["AC-FOO-001"], "covers") == "R-FOO-001"
    assert field(by_id["AC-FOO-002"], "result") == "fail"
    assert field(by_id["AC-FOO-002"], "covers") == "R-FOO-002"
    assert field(by_id["AC-FOO-002"], "failure_detail") == {
        "message": "result.foo equals 5 failed",
        "expected": 5,
        "actual": 3,
    }
    assert field(by_id["AC-FOO-002"], "failure_origin") == "implementation"

    assert field(comp_report, "requirement_results") == {
        "R-FOO-001": "pass",
        "R-FOO-002": "fail",
    }
    assert field(comp_report, "overall") == "fail"

    # The whole report is handed on as read, not reduced to an aggregate.
    assert comp_report == v