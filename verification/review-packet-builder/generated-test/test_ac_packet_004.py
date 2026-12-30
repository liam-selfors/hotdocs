# hotdocs-criterion: sha256:db47f509196b42d70a1ab18a044647f36a6c9bdb79e5208cb68e99ccefde4102
"""AC-PACKET-004: verification_results shows each criterion's result
individually, not only an aggregate pass/fail (R-PACKET-004)."""

import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


PASSING = {
    "id": "AC-FOO-001",
    "covers": "R-FOO-001",
    "kind": "compiled",
    "result": "pass",
}

FAILING = {
    "id": "AC-FOO-002",
    "covers": "R-FOO-002",
    "kind": "compiled",
    "result": "fail",
    "failure_detail": {"message": "result.foo equals 5 failed", "expected": 5, "actual": 3},
    "failure_origin": "implementation",
}


def _report():
    return {
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": {
                    "overall": "fail",
                    "mutation_score": 1.0,
                    "criteria": [dict(PASSING), dict(FAILING)],
                },
                "license_scan": {
                    "component_id": "comp-foo",
                    "evaluated": True,
                    "blocked": False,
                    "matches": [],
                },
                "secret_scan": None,
            },
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }


def _git(repo_root, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test User",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _write_stand_in(repo_root, log_path):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(_report()) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker_calls.log"
    _git(repo_root, "init", "-b", "main")
    (repo_root / "specs").mkdir()
    (repo_root / "specs" / "README.md").write_text("# Specs\n", encoding="utf-8")
    _write_stand_in(repo_root, log_path)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root, log_path


def test_verification_results_lists_each_criterion_individually(tmp_path):
    repo_root, log_path = _make_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert log_path.is_file(), "the provenance-tracker stand-in was never called"
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    results = field(packet, "verification_results")
    assert "comp-foo" in results
    report = results["comp-foo"]

    # Not just an aggregate verdict: the per-criterion breakdown is present.
    assert has_field(report, "criteria"), "verification_results holds no per-criterion breakdown"
    criteria = list(field(report, "criteria"))
    assert len(criteria) == 2

    by_id = {field(c, "id"): c for c in criteria}
    assert set(by_id) == {"AC-FOO-001", "AC-FOO-002"}

    passing = by_id["AC-FOO-001"]
    failing = by_id["AC-FOO-002"]
    assert field(passing, "result") == "pass"
    assert field(passing, "covers") == "R-FOO-001"
    assert field(failing, "result") == "fail"
    assert field(failing, "covers") == "R-FOO-002"

    # Both individual outcomes are visible side by side.
    assert sorted(field(c, "result") for c in criteria) == ["fail", "pass"]